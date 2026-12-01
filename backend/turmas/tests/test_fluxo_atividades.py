from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from ..models import Activity, Classroom, Enrollment, Grade, Module


User = get_user_model()


class FluxoCompletoAtividadesTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.professor = User.objects.create_user(
            email="professor.fluxo@example.com",
            password="Senha@123",
            nome="Professor Fluxo",
            role="professor",
        )
        self.aluno = User.objects.create_user(
            email="aluno.fluxo@example.com",
            password="Senha@123",
            nome="Aluno Fluxo",
            role="aluno",
        )
        self.turma = Classroom.objects.create(
            professor=self.professor,
            nome="Turma Fluxo Completo",
            codigo_acesso="FLUXO001",
            ativo=True,
        )
        Enrollment.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            ativo=True,
        )
        self.modulo = Module.objects.create(
            turma=self.turma,
            nome="Unidade Fluxo",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
            ativo=True,
        )

    def autenticar(self, usuario):
        self.client.force_authenticate(user=usuario)

    def test_fluxo_completo_da_atividade_ate_o_resumo(self):
        self.autenticar(self.professor)

        response = self.client.post(
            reverse(
                "classrooms-professor-activities",
                args=[self.turma.pk],
            ),
            {
                "modulo": self.modulo.pk,
                "titulo": "Prova fluxo completo",
                "descricao": "Fluxo integrado",
                "tipo": Activity.TIPO_PROVA,
                "pontuada": True,
                "peso": "10",
                "data_entrega": (
                    timezone.localdate() + timedelta(days=10)
                ).isoformat(),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        atividade = Activity.objects.get(pk=response.data["id"])

        response = self.client.post(
            reverse(
                "classrooms-professor-module-questions",
                args=[self.turma.pk, self.modulo.pk],
            ),
            {
                "enunciado": "Qual é a resposta correta?",
                "alternativa_a": "A",
                "alternativa_b": "B",
                "resposta_correta": "B",
                "justificativa": "A alternativa B está correta.",
                "dificuldade": "facil",
                "no_banco": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        questao_id = response.data["id"]

        response = self.client.post(
            reverse(
                "classrooms-professor-activity-questions",
                args=[self.turma.pk, atividade.pk],
            ),
            {"questao_id": questao_id},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)

        response = self.client.post(
            reverse(
                "classrooms-professor-activity-publish",
                args=[self.turma.pk, atividade.pk],
            ),
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)

        self.autenticar(self.aluno)

        response = self.client.post(
            reverse(
                "classrooms-student-activity-attempt-start",
                args=[self.turma.pk, atividade.pk],
            ),
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        tentativa = response.data
        tentativa_id = tentativa["id"]
        tentativa_numero = tentativa["tentativa"]
        respostas = tentativa["respostas"]
        self.assertEqual(len(respostas), 1)

        response = self.client.patch(
            reverse(
                "classrooms-student-activity-attempt-answers",
                args=[self.turma.pk, atividade.pk, tentativa_numero],
            ),
            {
                "respostas": [
                    {
                        "questao_id": questao_id,
                        "resposta": "B",
                    },
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)

        response = self.client.post(
            reverse(
                "classrooms-student-activity-attempt-submit",
                args=[self.turma.pk, atividade.pk, tentativa_numero],
            ),
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "entregue")

        grade = Grade.objects.get(
            aluno=self.aluno,
            turma=self.turma,
            atividade=atividade,
        )
        self.assertEqual(grade.valor, Decimal("10.00"))
        self.assertEqual(grade.origem, "automatica")
        self.assertEqual(grade.valor_automatico, Decimal("10.00"))

        abas = self.client.get(
            reverse(
                "classrooms-student-activity-tabs",
                args=[self.turma.pk],
            )
        )
        self.assertEqual(abas.status_code, 200)
        self.assertEqual(len(abas.data["concluidas"]), 1)
        self.assertEqual(len(abas.data["pendentes"]), 0)

        resumo = self.client.get(
            reverse(
                "classrooms-student-grades-summary",
                args=[self.turma.pk],
            )
        )
        self.assertEqual(resumo.status_code, 200)
        self.assertEqual(resumo.data["media"], Decimal("10.00"))
        self.assertFalse(resumo.data["parcial"])

