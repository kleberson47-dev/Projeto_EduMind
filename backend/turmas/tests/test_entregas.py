from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from ..models import (
    Activity,
    ActivityQuestion,
    Classroom,
    Enrollment,
    Grade,
    Module,
    PrazoIndividual,
    Question,
    Submission,
)
from ..services_entregas import (
    conceder_prazo,
    decidir_atraso,
    entregar_tentativa,
    entregar_trabalho,
    finalizar_tentativas_expiradas,
    gabarito_liberado,
    iniciar_tentativa,
    pode_entregar,
    prazo_encerrado,
    prazo_efetivo,
    responder_revisao,
    salvar_respostas,
    solicitar_revisao,
)


User = get_user_model()


class BaseEntregasTestCase(TestCase):
    def setUp(self):
        self.professor = User.objects.create_user(
            email="professor-entregas@example.com",
            password="senha",
            nome="Professor Entregas",
            role="professor",
        )
        self.aluno = User.objects.create_user(
            email="aluno-entregas@example.com",
            password="senha",
            nome="Aluno Entregas",
            role="aluno",
        )
        self.turma = Classroom.objects.create(
            professor=self.professor,
            nome="Turma Entregas",
            codigo_acesso="ENTREGAS001",
            ativo=True,
        )
        Enrollment.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            ativo=True,
        )
        self.modulo = Module.objects.create(
            turma=self.turma,
            nome="Módulo Entregas",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
            ativo=True,
        )

    def criar_atividade(self, tipo=Activity.TIPO_PROVA, **dados):
        valores = {
            "turma": self.turma,
            "modulo": self.modulo,
            "titulo": "Atividade Entrega",
            "tipo": tipo,
            "pontuada": tipo != Activity.TIPO_LISTA,
            "peso": Decimal("10.00") if tipo != Activity.TIPO_LISTA else None,
            "data_entrega": timezone.localdate() + timedelta(days=5),
            "publicado": True,
            "ativo": True,
        }
        valores.update(dados)
        return Activity.objects.create(**valores)

    def criar_questao(self, enunciado="Quanto é 2 + 2?", correta="4"):
        questao = Question.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            enunciado=enunciado,
            alternativa_a="3",
            alternativa_b=correta,
            alternativa_c="",
            alternativa_d="",
            alternativa_e="",
            resposta_correta=correta,
            dificuldade=Question.DIFICULDADE_FACIL,
            no_banco=True,
            ativo=True,
        )
        questao.full_clean()
        return questao

    def vincular_questao(self, atividade, questao, ordem=1):
        vinculo = ActivityQuestion(
            atividade=atividade,
            questao=questao,
            ordem=ordem,
        )
        vinculo.full_clean()
        vinculo.save()
        return vinculo


class EntregasServiceTests(BaseEntregasTestCase):
    def test_segunda_entrega_de_prova_e_bloqueio_apos_entregar(self):
        atividade = self.criar_atividade()
        questao = self.criar_questao()
        self.vincular_questao(atividade, questao)

        tentativa = iniciar_tentativa(atividade, self.aluno)
        resposta = tentativa.respostas.first()
        salvar_respostas(tentativa, {
            str(resposta.questao_id): questao.resposta_correta,
        })
        entregue = entregar_tentativa(tentativa)

        self.assertEqual(entregue.status, Submission.STATUS_ENTREGUE)
        self.assertTrue(
            Grade.objects.filter(
                atividade=atividade,
                aluno=self.aluno,
                origem="automatica",
            ).exists()
        )
        with self.assertRaises(ValidationError):
            iniciar_tentativa(atividade, self.aluno)

    def test_prazo_vale_ate_o_dia_entire_inclusive(self):
        atividade = self.criar_atividade(
            data_entrega=timezone.localdate(),
        )
        with mock.patch(
            "turmas.services_entregas.timezone.localdate",
            return_value=atividade.data_entrega,
        ):
            self.assertFalse(prazo_encerrado(atividade, self.aluno))
            pode_entregar(atividade, self.aluno)

        with mock.patch(
            "turmas.services_entregas.timezone.localdate",
            return_value=atividade.data_entrega + timedelta(days=1),
        ):
            self.assertTrue(prazo_encerrado(atividade, self.aluno))
            with self.assertRaises(ValidationError):
                pode_entregar(atividade, self.aluno)

    def test_reenvio_trabalho_atrasado_decisao_aceita_e_recusada(self):
        atividade = self.criar_atividade(
            tipo=Activity.TIPO_TRABALHO,
            pontuada=True,
            peso=Decimal("8.00"),
            data_entrega=timezone.localdate() - timedelta(days=1),
            max_revisoes=1,
        )

        primeira = entregar_trabalho(
            atividade,
            self.aluno,
            texto="Primeira versão",
        )
        self.assertEqual(primeira.tentativa, 1)
        self.assertTrue(primeira.atrasada)
        self.assertEqual(
            primeira.decisao_atraso,
            Submission.DECISAO_PENDENTE,
        )

        segunda = entregar_trabalho(
            atividade,
            self.aluno,
            texto="Segunda versão",
        )
        self.assertEqual(segunda.tentativa, 2)

        decidir_atraso(primeira, aceitar=True)
        self.assertEqual(
            primeira.decisao_atraso,
            Submission.DECISAO_ACEITA,
        )

        decidir_atraso(
            segunda,
            aceitar=False,
        )
        grade = Grade.objects.get(
            atividade=atividade,
            aluno=self.aluno,
            turma=self.turma,
        )
        self.assertEqual(grade.valor, Decimal("0.00"))

    def test_revisao_respeita_limite_janela_e_pedido_aberto(self):
        atividade = self.criar_atividade(
            tipo=Activity.TIPO_TRABALHO,
            pontuada=True,
            peso=Decimal("8.00"),
            data_entrega=timezone.localdate() + timedelta(days=3),
            max_revisoes=1,
        )
        entrega = entregar_trabalho(
            atividade,
            self.aluno,
            texto="Entregue para revisão",
        )

        entrega = solicitar_revisao(entrega)
        self.assertTrue(entrega.revisao_solicitada)
        with self.assertRaises(ValidationError):
            solicitar_revisao(entrega)

        entrega = responder_revisao(entrega, "Ajuste o segundo parágrafo.")
        self.assertIsNotNone(entrega.revisado_em)
        self.assertFalse(entrega.revisao_solicitada)

        segunda = entregar_trabalho(
            atividade,
            self.aluno,
            texto="Nova entrega",
        )
        with mock.patch(
            "turmas.services_entregas.timezone.localdate",
            return_value=atividade.data_entrega + timedelta(days=1),
        ):
            with self.assertRaises(ValidationError):
                solicitar_revisao(segunda)
        with self.assertRaises(ValidationError):
            responder_revisao(segunda, "Resposta fora de janela")

    def test_gabarito_oculto_antes_da_liberacao_e_lista_pontuada_na_entrega(self):
        atividade = self.criar_atividade(
            data_entrega=timezone.localdate(),
        )
        questao = self.criar_questao()
        self.vincular_questao(atividade, questao)
        entrega = iniciar_tentativa(atividade, self.aluno)

        salvar_respostas(entrega, {
            str(questao.pk): questao.resposta_correta,
        })
        entrega = entregar_tentativa(entrega)
        with mock.patch(
            "turmas.services_entregas.timezone.localdate",
            return_value=atividade.data_entrega,
        ):
            self.assertFalse(gabarito_liberado(entrega))
        with mock.patch(
            "turmas.services_entregas.timezone.localdate",
            return_value=atividade.data_entrega + timedelta(days=1),
        ):
            self.assertTrue(gabarito_liberado(entrega))

    def test_tentativa_expirada_corrige_respostas(self):
        atividade = self.criar_atividade(
            data_entrega=timezone.localdate() - timedelta(days=1),
        )
        questao = self.criar_questao()
        self.vincular_questao(atividade, questao)

        entrega = Submission.objects.create(
            atividade=atividade,
            aluno=self.aluno,
            tentativa=1,
            status=Submission.STATUS_EM_ANDAMENTO,
            iniciada_em=timezone.now(),
        )
        from ..models import SubmissionAnswer
        SubmissionAnswer.objects.create(
            submission=entrega,
            questao=questao,
            ordem=1,
            alternativas_ordem=["B", "A"],
            resposta_marcada=questao.resposta_correta,
        )

        finalizadas = finalizar_tentativas_expiradas(atividade)
        entrega.refresh_from_db()
        self.assertIn(entrega, finalizadas)
        self.assertEqual(entrega.status, Submission.STATUS_ENTREGUE)

    def test_lista_nao_pontuada_e_prazo_individual(self):
        atividade = self.criar_atividade(
            tipo=Activity.TIPO_LISTA,
            pontuada=False,
            peso=None,
            data_entrega=None,
        )
        questao = self.criar_questao()
        self.vincular_questao(atividade, questao)

        primeira = iniciar_tentativa(atividade, self.aluno)
        segunda = iniciar_tentativa(atividade, self.aluno)
        self.assertEqual(primeira.pk, segunda.pk)

        segunda = entregar_tentativa(segunda)
        terceira = iniciar_tentativa(atividade, self.aluno)
        self.assertNotEqual(segunda.pk, terceira.pk)

        prazo = conceder_prazo(
            atividade,
            self.aluno,
            timezone.localdate() + timedelta(days=10),
            self.professor,
        )
        self.assertEqual(
            prazo_efetivo(atividade, self.aluno),
            prazo.nova_data_entrega,
        )
        self.assertFalse(prazo_encerrado(atividade, self.aluno))
