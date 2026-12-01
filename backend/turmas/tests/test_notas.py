from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.utils import timezone

from ..models import Activity, Classroom, Enrollment, Grade, Module
from ..serializers.activity_serializers import (
    ActivityAlunoSerializer,
    ResumoAlunoSerializer,
    ResumoMediaSerializer,
    ResumoTurmaSerializer,
)
from ..services_atividades import (
    calcular_status_lote,
    obter_resumo_aluno,
    obter_resumo_atividades_turma,
)
from ..services_notas import (
    arredondar_nota,
    calcular_media_final,
    calcular_media_modulo,
    elegivel_recuperacao,
    nota_efetiva_modulo,
    nota_efetiva_prova,
)


User = get_user_model()


class SerializersResumoEtapa4TestCase(TestCase):
    def setUp(self):
        self.professor = User.objects.create_user(
            email="professor-notas4@example.com",
            password="senha",
            nome="Professor Notas",
            role="professor",
        )
        self.aluno = User.objects.create_user(
            email="aluno-notas4@example.com",
            password="senha",
            nome="Aluno Notas",
            role="aluno",
        )
        self.turma = Classroom.objects.create(
            professor=self.professor,
            nome="Turma notas 4",
            codigo_acesso="NOTAS0004",
            ativo=True,
        )
        Enrollment.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            ativo=True,
        )
        self.modulo = Module.objects.create(
            turma=self.turma,
            nome="Unidade 1",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
            ativo=True,
        )
        self.atividade = Activity.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            titulo="Prova seriada",
            tipo=Activity.TIPO_PROVA,
            pontuada=True,
            peso=Decimal("6.00"),
            data_entrega=timezone.localdate() + timedelta(days=5),
            publicado=True,
            ativo=True,
        )
        Grade.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            atividade=self.atividade,
            valor=Decimal("5.99"),
            origem="automatica",
            valor_automatico=Decimal("5.99"),
        )

    def test_activity_aluno_serializer_recebe_status_e_nota_em_lote(self):
        dados_lote = calcular_status_lote([self.atividade], self.aluno)
        serializer = ActivityAlunoSerializer(
            self.atividade,
            context={"status_atividades": dados_lote},
        )

        self.assertEqual(serializer.data["status"], "concluida")
        self.assertEqual(serializer.data["nota"], "5.99")
        self.assertIn("prazo_efetivo", serializer.data)

    def test_resumo_media_turma_e_aluno_serializer(self):
        resultado_modulo = calcular_media_modulo(
            self.aluno,
            self.modulo,
        )
        serializer_media = ResumoMediaSerializer({
            "modulo_id": self.modulo.pk,
            "nome": self.modulo.nome,
            **resultado_modulo,
        })
        self.assertIn("media", serializer_media.data)
        self.assertIn("parcial", serializer_media.data)

        resultado_final = calcular_media_final(
            self.aluno,
            self.turma,
        )
        self.assertIsNotNone(resultado_final["media"])

        resumo_turma = obter_resumo_atividades_turma(self.turma)
        serializer_turma = ResumoTurmaSerializer(resumo_turma)
        self.assertEqual(serializer_turma.data["total"], 1)

        resumo_aluno = obter_resumo_aluno(
            self.aluno,
            self.turma,
        )
        serializer_aluno = ResumoAlunoSerializer(resumo_aluno)
        self.assertEqual(serializer_aluno.data["concluidas"], 1)

    def test_arredondamento_limite_e_nota_por_questao(self):
        self.assertEqual(arredondar_nota(Decimal("9.99")), Decimal("10.00"))
        self.assertEqual(arredondar_nota(Decimal("5.99")), Decimal("6.00"))

        acertos = 3
        total = 4
        peso = Decimal("8.00")
        nota = peso * Decimal(acertos) / Decimal(total)
        self.assertEqual(arredondar_nota(nota), Decimal("6.00"))

    def test_media_parcial_e_distribuicoes_media_livre(self):
        segunda = Activity.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            titulo="Trabalho",
            tipo=Activity.TIPO_TRABALHO,
            pontuada=True,
            peso=Decimal("4.00"),
            data_entrega=timezone.localdate() + timedelta(days=7),
            publicado=True,
            ativo=True,
        )

        resultado = calcular_media_modulo(self.aluno, self.modulo)
        self.assertTrue(resultado["parcial"])
        self.assertEqual(resultado["media"], Decimal("6.00"))

        Grade.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            atividade=segunda,
            valor=Decimal("8.00"),
            origem="automatica",
            valor_automatico=Decimal("8.00"),
        )
        resultado = calcular_media_modulo(self.aluno, self.modulo)
        self.assertFalse(resultado["parcial"])
        self.assertEqual(resultado["media"], Decimal("6.79"))

        self.modulo.modo_distribuicao = Module.DISTRIBUICAO_MEDIA
        self.modulo.save(update_fields=["modo_distribuicao"])
        resultado = calcular_media_modulo(self.aluno, self.modulo)
        self.assertFalse(resultado["parcial"])
        self.assertEqual(resultado["media"], Decimal("7.00"))

    def test_elegibilidade_e_recuperacao_por_prova(self):
        grade_original = Grade.objects.get(
            aluno=self.aluno,
            turma=self.turma,
            atividade=self.atividade,
        )
        grade_original.valor = Decimal("5.50")
        grade_original.save(update_fields=["valor"])

        recuperacao = Activity.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            titulo="Recuperação prova",
            tipo=Activity.TIPO_RECUPERACAO,
            pontuada=True,
            peso=Decimal("10.00"),
            data_entrega=timezone.localdate() + timedelta(days=10),
            publicado=True,
            ativo=True,
            modo_recuperacao=Activity.RECUPERACAO_PROVA,
        )
        Grade.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            atividade=recuperacao,
            valor=Decimal("8.00"),
            origem="automatica",
            valor_automatico=Decimal("8.00"),
        )

        self.assertTrue(elegivel_recuperacao(self.aluno, self.modulo))
        nota = nota_efetiva_prova(self.aluno, self.atividade)
        self.assertEqual(nota, Decimal("5.50"))

        grade_rec = Grade.objects.get(
            aluno=self.aluno,
            turma=self.turma,
            atividade=recuperacao,
        )
        grade_rec.valor = Decimal("10.00")
        grade_rec.save(update_fields=["valor"])
        nota = nota_efetiva_prova(self.aluno, self.atividade)
        self.assertEqual(nota, Decimal("6.00"))

        grade_original.refresh_from_db()
        self.assertEqual(grade_original.valor, Decimal("5.50"))

    def test_recuperacao_por_unidade_somente_aumenta_media(self):
        recuperacao = Activity.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            titulo="Recuperação unidade",
            tipo=Activity.TIPO_RECUPERACAO,
            pontuada=True,
            peso=Decimal("10.00"),
            data_entrega=timezone.localdate() + timedelta(days=10),
            publicado=True,
            ativo=True,
            modo_recuperacao=Activity.RECUPERACAO_UNIDADE,
        )
        Grade.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            atividade=recuperacao,
            valor=Decimal("8.00"),
            origem="automatica",
            valor_automatico=Decimal("8.00"),
        )

        resultado = nota_efetiva_modulo(self.aluno, self.modulo)
        self.assertEqual(resultado["media"], Decimal("8.00"))

        grade_rec = Grade.objects.get(
            aluno=self.aluno,
            turma=self.turma,
            atividade=recuperacao,
        )
        grade_rec.valor = Decimal("4.00")
        grade_rec.save(update_fields=["valor"])
        resultado = nota_efetiva_modulo(self.aluno, self.modulo)
        self.assertEqual(resultado["media"], Decimal("6.00"))

    def test_media_final_ignora_unidades_sem_grade(self):
        vazio = Module.objects.create(
            turma=self.turma,
            nome="Unidade vazia",
            ordem=2,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
            ativo=True,
        )
        resultado = calcular_media_final(self.aluno, self.turma)
        self.assertEqual(resultado["media"], Decimal("6.00"))
        self.assertEqual(
            [item["modulo_id"] for item in resultado["modulos"]],
            [self.modulo.pk],
        )
        self.assertTrue(vazio.pk not in [
            item["modulo_id"] for item in resultado["modulos"]
        ])

    def test_status_lote_nao_consulta_prazos_por_item(self):
        atividades = [
            self.atividade,
        ]
        with CaptureQueriesContext(connection) as queries:
            calcular_status_lote(atividades, self.aluno)
        self.assertLessEqual(len(queries), 4)
