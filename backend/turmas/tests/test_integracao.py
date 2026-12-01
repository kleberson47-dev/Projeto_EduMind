from decimal import Decimal
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from ..models import (
    Activity,
    ActivityQuestion,
    Classroom,
    Enrollment,
    Grade,
    Module,
    Question,
)


User = get_user_model()


class ApiIntegracaoTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.professor = User.objects.create_user(
            email="professor.integracao@example.com",
            password="Senha@123",
            nome="Professor Integração",
            role="professor",
        )
        self.outro_professor = User.objects.create_user(
            email="outro.professor.integracao@example.com",
            password="Senha@123",
            nome="Outro Professor",
            role="professor",
        )
        self.aluno = User.objects.create_user(
            email="aluno.integracao@example.com",
            password="Senha@123",
            nome="Aluno Integração",
            role="aluno",
        )
        self.outro_aluno = User.objects.create_user(
            email="outro.aluno.integracao@example.com",
            password="Senha@123",
            nome="Outro Aluno",
            role="aluno",
        )
        self.turma = Classroom.objects.create(
            professor=self.professor,
            nome="Turma Integração",
            codigo_acesso="INTEGRA01",
            ativo=True,
        )
        self.outra_turma = Classroom.objects.create(
            professor=self.outro_professor,
            nome="Outra Turma Integração",
            codigo_acesso="INTEGRA02",
            ativo=True,
        )
        Enrollment.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            ativo=True,
        )
        self.modulo = Module.objects.create(
            turma=self.turma,
            nome="Unidade Integração",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
            ativo=True,
        )
        self.atividade = Activity.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            titulo="Prova Integração",
            tipo=Activity.TIPO_PROVA,
            pontuada=True,
            peso=Decimal("10.00"),
            data_entrega=timezone.localdate() + timedelta(days=10),
            publicado=True,
            ativo=True,
        )

    def autenticar(self, usuario):
        self.client.force_authenticate(user=usuario)

    def test_rotas_protegidas_exigem_autenticacao(self):
        url = reverse(
            "classrooms-professor-modules",
            args=[self.turma.pk],
        )
        response = self.client.get(url)
        self.assertIn(response.status_code, (401, 403))

    def test_aluno_lista_atividades_apenas_de_turma_matriculada(self):
        self.autenticar(self.aluno)
        response = self.client.get(
            reverse(
                "classrooms-student-activities",
                args=[self.turma.pk],
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)

        response = self.client.get(
            reverse(
                "classrooms-student-activities",
                args=[self.outra_turma.pk],
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 0)

    def test_professor_somente_pode_acessar_turma_propria(self):
        self.autenticar(self.professor)
        response = self.client.get(
            reverse(
                "classrooms-professor-modules",
                args=[self.turma.pk],
            )
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.get(
            reverse(
                "classrooms-professor-modules",
                args=[self.outra_turma.pk],
            )
        )
        self.assertEqual(response.status_code, 404)

    def test_perfil_aluno_e_barrado_em_rotas_do_professor(self):
        self.autenticar(self.aluno)
        response = self.client.get(
            reverse(
                "classrooms-professor-modules",
                args=[self.turma.pk],
            )
        )
        self.assertIn(response.status_code, (403, 404))

    def test_criar_atualizar_e_desativar_modulo_por_api(self):
        self.autenticar(self.professor)
        url_lista = reverse(
            "classrooms-professor-modules",
            args=[self.turma.pk],
        )
        response = self.client.post(
            url_lista,
            {"nome": "Novo módulo"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        modulo_id = response.data["id"]

        url_detalhe = reverse(
            "classrooms-professor-module-detail",
            args=[self.turma.pk, modulo_id],
        )
        response = self.client.patch(
            url_detalhe,
            {"nome": "Módulo atualizado"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["nome"], "Módulo atualizado")

        response = self.client.delete(url_detalhe)
        self.assertEqual(response.status_code, 204)

    def test_criar_listar_editar_e_desativar_questao_por_api(self):
        self.autenticar(self.professor)
        url_lista = reverse(
            "classrooms-professor-module-questions",
            args=[self.turma.pk, self.modulo.pk],
        )
        response = self.client.post(
            url_lista,
            {
                "enunciado": "Quanto é 2 + 2?",
                "alternativa_a": "3",
                "alternativa_b": "4",
                "resposta_correta": "4",
                "dificuldade": "facil",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        questao_id = response.data["id"]

        response = self.client.get(url_lista)
        self.assertEqual(response.status_code, 200)

        url_detalhe = reverse(
            "classrooms-professor-module-question-detail",
            args=[self.turma.pk, self.modulo.pk, questao_id],
        )
        response = self.client.patch(
            url_detalhe,
            {"enunciado": "Quanto vale 2 mais 2?"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.delete(url_detalhe)
        self.assertEqual(response.status_code, 204)

    def test_vincular_e_remover_questao_da_atividade_por_api(self):
        self.atividade.publicado = False
        self.atividade.save(update_fields=["publicado"])
        questao = Question.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            enunciado="Qual alternativa é correta?",
            alternativa_a="A",
            alternativa_b="B",
            resposta_correta="B",
            no_banco=True,
            ativo=True,
        )
        self.autenticar(self.professor)
        url = reverse(
            "classrooms-professor-activity-questions",
            args=[self.turma.pk, self.atividade.pk],
        )
        response = self.client.post(
            url,
            {"questao_id": questao.pk},
            format="json",
        )
        self.assertEqual(response.status_code, 201)

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

        response = self.client.delete(
            url,
            {"questao_id": questao.pk},
            format="json",
        )
        self.assertEqual(response.status_code, 204)

    def test_publicacao_sem_questoes_e_bad_request(self):
        self.autenticar(self.professor)
        url = reverse(
            "classrooms-professor-activity-publish",
            args=[self.turma.pk, self.atividade.pk],
        )
        response = self.client.post(url, {}, format="json")
        self.assertIn(response.status_code, (400, 404))

    def test_nota_duplicada_retorna_bad_request(self):
        Grade.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            atividade=self.atividade,
            valor=Decimal("8.00"),
        )
        self.autenticar(self.professor)
        url = reverse(
            "classrooms-professor-grades",
            args=[self.turma.pk],
        )
        response = self.client.post(
            url,
            {
                "aluno": self.aluno.pk,
                "atividade": self.atividade.pk,
                "valor": "9.00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_resumos_e_abas_retorna_status_http(self):
        self.autenticar(self.aluno)
        abas = self.client.get(
            reverse(
                "classrooms-student-activity-tabs",
                args=[self.turma.pk],
            )
        )
        resumo = self.client.get(
            reverse(
                "classrooms-student-grades-summary",
                args=[self.turma.pk],
            )
        )
        self.assertEqual(abas.status_code, 200)
        self.assertEqual(resumo.status_code, 200)
        self.assertIn("pendentes", abas.data)
        self.assertIn("concluidas", abas.data)

        self.autenticar(self.professor)
        professor = self.client.get(
            reverse(
                "classrooms-professor-summary",
                args=[self.turma.pk],
            )
        )
        dashboard = self.client.get(
            reverse("professor-summary"),
        )
        self.assertEqual(professor.status_code, 200)
        self.assertEqual(dashboard.status_code, 200)
