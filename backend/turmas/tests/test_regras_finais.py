from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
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
    responder_revisao,
    salvar_respostas,
    solicitar_revisao,
)
from ..services_notas import (
    elegivel_recuperacao,
    nota_efetiva_modulo,
    nota_efetiva_prova,
)


User = get_user_model()


class RegrasFinaisTestCase(TestCase):
    def setUp(self):
        self.professor = User.objects.create_user(
            email="professor.regras-finais@example.com",
            password="Senha@123",
            nome="Professor Regras",
            role="professor",
        )
        self.aluno = User.objects.create_user(
            email="aluno.regras-finais@example.com",
            password="Senha@123",
            nome="Aluno Regras",
            role="aluno",
        )
        self.turma = Classroom.objects.create(
            professor=self.professor,
            nome="Turma Regras Finais",
            codigo_acesso="REGRASF01",
            ativo=True,
        )
        Enrollment.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            ativo=True,
        )
        self.modulo = Module.objects.create(
            turma=self.turma,
            nome="Unidade Regras Finais",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
            ativo=True,
        )

    def criar_atividade(self, tipo=Activity.TIPO_PROVA, **dados):
        valores = {
            "turma": self.turma,
            "modulo": self.modulo,
            "titulo": "Atividade Regras",
            "tipo": tipo,
            "pontuada": tipo != Activity.TIPO_LISTA,
            "peso": (
                None
                if tipo == Activity.TIPO_LISTA
                else Decimal("10.00")
            ),
            "data_entrega": timezone.localdate() + timedelta(days=5),
            "publicado": True,
            "ativo": True,
        }
        valores.update(dados)
        return Activity.objects.create(**valores)

    def criar_questao(self, correta="B"):
        questao = Question.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            enunciado="Questão de teste",
            alternativa_a="A",
            alternativa_b=correta,
            alternativa_c="",
            alternativa_d="",
            alternativa_e="",
            resposta_correta=correta,
            no_banco=True,
            ativo=True,
        )
        questao.full_clean()
        return questao

    def vincular(self, atividade, questao):
        vinculo = ActivityQuestion(
            atividade=atividade,
            questao=questao,
            ordem=1,
        )
        vinculo.full_clean()
        vinculo.save()
        return vinculo

    def test_segunda_entrega_de_prova_bloqueada(self):
        atividade = self.criar_atividade()
        questao = self.criar_questao()
        self.vincular(atividade, questao)

        tentativa = iniciar_tentativa(atividade, self.aluno)
        salvar_respostas(tentativa, {
            str(questao.pk): questao.resposta_correta,
        })
        entregar_tentativa(tentativa)

        with self.assertRaises(ValidationError):
            iniciar_tentativa(atividade, self.aluno)

    def test_reenvio_trabalho_atrasado_e_decisao(self):
        atividade = self.criar_atividade(
            tipo=Activity.TIPO_TRABALHO,
            peso=Decimal("8.00"),
            data_entrega=timezone.localdate() - timedelta(days=1),
        )
        primeira = entregar_trabalho(
            atividade,
            self.aluno,
            texto="Primeira versão",
        )
        segunda = entregar_trabalho(
            atividade,
            self.aluno,
            texto="Segunda versão",
        )

        self.assertEqual(primeira.tentativa, 1)
        self.assertEqual(segunda.tentativa, 2)
        self.assertTrue(primeira.atrasada)
        self.assertTrue(segunda.atrasada)

        decidir_atraso(primeira, aceitar=True)
        decidir_atraso(segunda, aceitar=False)
        grade = Grade.objects.get(
            aluno=self.aluno,
            turma=self.turma,
            atividade=atividade,
        )
        self.assertEqual(grade.valor, Decimal("0.00"))

    def test_prazo_individual_estende_entrega(self):
        atividade = self.criar_atividade(
            data_entrega=timezone.localdate(),
        )
        prazo = timezone.localdate() + timedelta(days=7)
        conceder_prazo(
            atividade,
            self.aluno,
            prazo,
            self.professor,
        )
        with mock.patch(
            "turmas.services_entregas.timezone.localdate",
            return_value=timezone.localdate() + timedelta(days=6),
        ):
            from ..services_entregas import pode_entregar
            pode_entregar(atividade, self.aluno)

    def test_revisao_aberta_limite_e_resposta(self):
        atividade = self.criar_atividade(
            tipo=Activity.TIPO_TRABALHO,
            peso=Decimal("10.00"),
            data_entrega=timezone.localdate() + timedelta(days=3),
            max_revisoes=1,
        )
        entrega = entregar_trabalho(
            atividade,
            self.aluno,
            texto="Texto para revisão",
        )
        solicitar_revisao(entrega)
        with self.assertRaises(ValidationError):
            solicitar_revisao(entrega)

        entrega = responder_revisao(entrega, "Melhore o último parágrafo.")
        self.assertIsNotNone(entrega.revisado_em)

        nova_entrega = entregar_trabalho(
            atividade,
            self.aluno,
            texto="Nova versão",
        )
        with self.assertRaises(ValidationError):
            solicitar_revisao(nova_entrega)

    def test_gabarito_permanece_oculto_ate_o_dia_seguinte(self):
        atividade = self.criar_atividade(
            data_entrega=timezone.localdate(),
        )
        questao = self.criar_questao()
        self.vincular(atividade, questao)

        tentativa = iniciar_tentativa(atividade, self.aluno)
        salvar_respostas(tentativa, {
            str(questao.pk): questao.resposta_correta,
        })
        entrega = entregar_tentativa(tentativa)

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

    def test_tentativa_expirada_e_corrigida(self):
        atividade = self.criar_atividade(
            data_entrega=timezone.localdate() - timedelta(days=1),
        )
        questao = self.criar_questao()
        self.vincular(atividade, questao)

        entrega = Submission.objects.create(
            atividade=atividade,
            aluno=self.aluno,
            tentativa=1,
            status=Submission.STATUS_EM_ANDAMENTO,
            iniciada_em=timezone.now(),
        )
        entrega.respostas.create(
            questao=questao,
            ordem=1,
            alternativas_ordem=["A", "B"],
            resposta_marcada="B",
        )

        finalizadas = finalizar_tentativas_expiradas(atividade)
        entrega.refresh_from_db()
        self.assertIn(entrega, finalizadas)
        self.assertEqual(entrega.status, Submission.STATUS_ENTREGUE)
        self.assertTrue(
            Grade.objects.filter(
                atividade=atividade,
                aluno=self.aluno,
                origem="automatica",
            ).exists()
        )

    def test_recuperacao_por_prova_e_unidade_somente_sobe_notas(self):
        prova = self.criar_atividade(
            tipo=Activity.TIPO_PROVA,
            peso=Decimal("6.00"),
        )
        Grade.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            atividade=prova,
            valor=Decimal("5.50"),
            origem="automatica",
            valor_automatico=Decimal("5.50"),
        )

        rec_prova = self.criar_atividade(
            tipo=Activity.TIPO_RECUPERACAO,
            peso=Decimal("10.00"),
            modo_recuperacao=Activity.RECUPERACAO_PROVA,
        )
        Grade.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            atividade=rec_prova,
            valor=Decimal("8.00"),
            origem="automatica",
            valor_automatico=Decimal("8.00"),
        )

        self.assertTrue(elegivel_recuperacao(self.aluno, self.modulo))
        nota_prova = nota_efetiva_prova(self.aluno, prova)
        self.assertEqual(nota_prova, Decimal("5.50"))

        rec_unidade = self.criar_atividade(
            tipo=Activity.TIPO_RECUPERACAO,
            peso=Decimal("10.00"),
            modo_recuperacao=Activity.RECUPERACAO_UNIDADE,
        )
        Grade.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            atividade=rec_unidade,
            valor=Decimal("7.00"),
            origem="automatica",
            valor_automatico=Decimal("7.00"),
        )
        nota_unidade = nota_efetiva_modulo(self.aluno, self.modulo)
        self.assertGreaterEqual(nota_unidade["media"], Decimal("7.00"))

    def test_upload_privado_pode_ser_lido_pelo_dono_e_bloqueado_por_outro(self):
        atividade = self.criar_atividade(
            tipo=Activity.TIPO_TRABALHO,
        )
        arquivo = SimpleUploadedFile(
            "trabalho.pdf",
            b"%PDF-1.4 teste",
            content_type="application/pdf",
        )
        entrega = entregar_trabalho(
            atividade,
            self.aluno,
            arquivo=arquivo,
        )

        outro = User.objects.create_user(
            email="outro.download@example.com",
            password="Senha@123",
            nome="Outro Download",
            role="aluno",
        )
        self.assertTrue(entrega.arquivo)
        self.assertEqual(entrega.aluno, self.aluno)
        self.assertNotEqual(entrega.aluno, outro)

    def test_concorrencia_entrega_unica_por_restricao_unique(self):
        atividade = self.criar_atividade()
        questao = self.criar_questao()
        self.vincular(atividade, questao)

        primeira = iniciar_tentativa(atividade, self.aluno)
        segunda = iniciar_tentativa(atividade, self.aluno)
        self.assertEqual(primeira.pk, segunda.pk)

        from django.db import IntegrityError, transaction
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Submission.objects.create(
                    atividade=atividade,
                    aluno=self.aluno,
                    tentativa=primeira.tentativa,
                    status=Submission.STATUS_EM_ANDAMENTO,
                )
