from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from ..models import (
    Activity,
    Classroom,
    Enrollment,
    Grade,
    Module,
    PrazoIndividual,
)
from ..services_entregas import entregar_trabalho

User = get_user_model()


class AtividadesGlobaisTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.hoje = timezone.localdate()

        self.professor = self.criar_usuario("prof.global@example.com", "Professor Global", "professor")
        self.outro_professor = self.criar_usuario("outro.prof.global@example.com", "Outro Professor", "professor")
        self.aluno = self.criar_usuario("aluno.global@example.com", "Aluno Global", "aluno")
        self.outro_aluno = self.criar_usuario("outro.aluno.global@example.com", "Outro Aluno", "aluno")

        self.turma_a = self.criar_turma(self.professor, "Programação Web", "GLOBAL001")
        self.turma_b = self.criar_turma(self.professor, "Banco de Dados", "GLOBAL002")
        self.turma_c = self.criar_turma(self.outro_professor, "Turma Alheia", "GLOBAL003")

        Enrollment.objects.create(aluno=self.aluno, turma=self.turma_a, ativo=True)
        Enrollment.objects.create(aluno=self.aluno, turma=self.turma_b, ativo=True)
        Enrollment.objects.create(aluno=self.outro_aluno, turma=self.turma_c, ativo=True)

        self.modulo_a = self.criar_modulo(self.turma_a)
        self.modulo_b = self.criar_modulo(self.turma_b)
        self.modulo_c = self.criar_modulo(self.turma_c)

        self.prova_a = self.criar_atividade(
            self.turma_a, self.modulo_a, "Prova A", Activity.TIPO_PROVA,
            data_entrega=self.hoje + timedelta(days=5),
        )
        self.rascunho_a = self.criar_atividade(
            self.turma_a, self.modulo_a, "Rascunho A", Activity.TIPO_PROVA,
            data_entrega=self.hoje + timedelta(days=6), publicado=False,
        )
        self.trabalho_b = self.criar_atividade(
            self.turma_b, self.modulo_b, "Trabalho B", Activity.TIPO_TRABALHO,
            data_entrega=self.hoje - timedelta(days=1),
        )
        self.atividade_c = self.criar_atividade(
            self.turma_c, self.modulo_c, "Atividade C", Activity.TIPO_PROVA,
            data_entrega=self.hoje + timedelta(days=3),
        )

    @staticmethod
    def criar_usuario(email, nome, role):
        return User.objects.create_user(email=email, password="Senha@123", nome=nome, role=role)

    @staticmethod
    def criar_turma(professor, nome, codigo):
        return Classroom.objects.create(
            professor=professor, nome=nome, codigo_acesso=codigo, ativo=True)

    @staticmethod
    def criar_modulo(turma):
        return Module.objects.create(
            turma=turma, nome="Unidade 1", ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE, ativo=True)

    @staticmethod
    def criar_atividade(turma, modulo, titulo, tipo, **extra):
        dados = {
            "turma": turma,
            "modulo": modulo,
            "titulo": titulo,
            "tipo": tipo,
            "pontuada": True,
            "peso": Decimal("5.00"),
            "publicado": True,
            "ativo": True,
        }
        dados.update(extra)
        return Activity.objects.create(**dados)

    def listar(self, nome_rota, usuario, **params):
        self.client.force_authenticate(user=usuario)
        return self.client.get(reverse(nome_rota), params)

    def titulos(self, response):
        return [item["titulo"] for item in response.data["results"]]


class AlunoAtividadesGlobaisTests(AtividadesGlobaisTestCase):
    def test_lista_apenas_publicadas_das_turmas_matriculadas(self):
        response = self.listar("student-activities", self.aluno)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertCountEqual(self.titulos(response), ["Prova A", "Trabalho B"])
        item = response.data["results"][0]
        self.assertIn("turma_nome", item)
        self.assertIn("status", item)
        self.assertIn("nota", item)

    def test_ordena_pelo_prazo_e_filtra_por_turma(self):
        todas = self.listar("student-activities", self.aluno)
        da_turma = self.listar("student-activities", self.aluno, turma=self.turma_a.pk)

        self.assertEqual(self.titulos(todas), ["Trabalho B", "Prova A"])
        self.assertEqual(self.titulos(da_turma), ["Prova A"])

    def test_filtra_por_status_e_valida_valor_invalido(self):
        em_atraso = self.listar("student-activities", self.aluno, status="atraso")
        pendentes = self.listar("student-activities", self.aluno, status="pendente")
        invalido = self.listar("student-activities", self.aluno, status="inexistente")

        self.assertEqual(self.titulos(em_atraso), ["Trabalho B"])
        self.assertEqual(self.titulos(pendentes), ["Prova A"])
        self.assertEqual(em_atraso.data["count"], 1)
        self.assertEqual(invalido.status_code, 400)

    def test_prazo_individual_altera_status_e_filtro_de_prazo(self):
        PrazoIndividual.objects.create(
            atividade=self.trabalho_b,
            aluno=self.aluno,
            nova_data_entrega=self.hoje + timedelta(days=10),
            criado_por=self.professor,
        )

        pendentes = self.listar("student-activities", self.aluno, status="pendente")
        a_partir = self.listar(
            "student-activities", self.aluno,
            prazo_de=(self.hoje + timedelta(days=8)).isoformat(),
        )

        self.assertCountEqual(self.titulos(pendentes), ["Prova A", "Trabalho B"])
        self.assertEqual(self.titulos(a_partir), ["Trabalho B"])

    def test_nota_aparece_como_concluida(self):
        Grade.objects.create(
            aluno=self.aluno, turma=self.turma_a, atividade=self.prova_a,
            valor=Decimal("4.50"), origem="automatica")

        response = self.listar("student-activities", self.aluno, status="concluida")

        self.assertEqual(self.titulos(response), ["Prova A"])
        self.assertEqual(response.data["results"][0]["nota"], "4.50")

    def test_nao_expoe_atividades_de_outras_turmas(self):
        response = self.listar("student-activities", self.outro_aluno)

        self.assertEqual(self.titulos(response), ["Atividade C"])

    def test_professor_e_anonimo_sao_barrados(self):
        professor = self.listar("student-activities", self.professor)
        self.client.force_authenticate(user=None)
        anonimo = self.client.get(reverse("student-activities"))

        self.assertEqual(professor.status_code, 403)
        self.assertEqual(anonimo.status_code, 401)

    def test_numero_de_consultas_nao_cresce_com_a_quantidade_de_atividades(self):
        with CaptureQueriesContext(connection) as antes:
            self.listar("student-activities", self.aluno)

        for indice in range(4):
            self.criar_atividade(
                self.turma_a, self.modulo_a, f"Extra {indice}", Activity.TIPO_PROVA,
                data_entrega=self.hoje + timedelta(days=20 + indice),
            )

        with CaptureQueriesContext(connection) as depois:
            response = self.listar("student-activities", self.aluno)

        self.assertEqual(response.data["count"], 6)
        self.assertEqual(len(depois), len(antes))


class ProfessorAtividadesGlobaisTests(AtividadesGlobaisTestCase):
    def test_lista_todas_as_turmas_do_professor_incluindo_rascunho(self):
        response = self.listar("professor-activities", self.professor)

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(
            self.titulos(response), ["Prova A", "Rascunho A", "Trabalho B"])
        item = response.data["results"][0]
        self.assertIn("turma", item)
        self.assertIn("turma_nome", item)
        self.assertIn("total_entregas", item)
        self.assertIn("entregas_a_corrigir", item)

    def test_nao_expoe_atividades_de_outro_professor(self):
        response = self.listar("professor-activities", self.outro_professor)

        self.assertEqual(self.titulos(response), ["Atividade C"])

    def test_filtra_por_turma_e_publicacao(self):
        da_turma = self.listar("professor-activities", self.professor, turma=self.turma_b.pk)
        rascunhos = self.listar("professor-activities", self.professor, publicado="false")
        alheia = self.listar("professor-activities", self.professor, turma=self.turma_c.pk)

        self.assertEqual(self.titulos(da_turma), ["Trabalho B"])
        self.assertEqual(self.titulos(rascunhos), ["Rascunho A"])
        self.assertEqual(alheia.data["count"], 0)

    def test_desativadas_so_aparecem_com_o_filtro_ativo(self):
        self.prova_a.ativo = False
        self.prova_a.save(update_fields=["ativo"])

        padrao = self.listar("professor-activities", self.professor)
        inativas = self.listar("professor-activities", self.professor, ativo="false")

        self.assertNotIn("Prova A", self.titulos(padrao))
        self.assertEqual(self.titulos(inativas), ["Prova A"])

    def test_conta_entregas_e_as_que_aguardam_correcao(self):
        entregar_trabalho(self.trabalho_b, self.aluno, texto="Minha entrega")

        antes = self.listar("professor-activities", self.professor, turma=self.turma_b.pk)
        Grade.objects.create(
            aluno=self.aluno, turma=self.turma_b, atividade=self.trabalho_b,
            valor=Decimal("3.00"), origem="manual")
        depois = self.listar("professor-activities", self.professor, turma=self.turma_b.pk)

        self.assertEqual(antes.data["results"][0]["total_entregas"], 1)
        self.assertEqual(antes.data["results"][0]["entregas_a_corrigir"], 1)
        self.assertEqual(depois.data["results"][0]["total_entregas"], 1)
        self.assertEqual(depois.data["results"][0]["entregas_a_corrigir"], 0)

    def test_aluno_e_anonimo_sao_barrados(self):
        aluno = self.listar("professor-activities", self.aluno)
        self.client.force_authenticate(user=None)
        anonimo = self.client.get(reverse("professor-activities"))

        self.assertEqual(aluno.status_code, 403)
        self.assertEqual(anonimo.status_code, 401)

    def test_numero_de_consultas_nao_cresce_com_a_quantidade_de_atividades(self):
        with CaptureQueriesContext(connection) as antes:
            self.listar("professor-activities", self.professor)

        for indice in range(4):
            self.criar_atividade(
                self.turma_a, self.modulo_a, f"Extra {indice}", Activity.TIPO_PROVA,
                data_entrega=self.hoje + timedelta(days=20 + indice),
            )

        with CaptureQueriesContext(connection) as depois:
            response = self.listar("professor-activities", self.professor)

        self.assertEqual(response.data["count"], 7)
        self.assertEqual(len(depois), len(antes))
