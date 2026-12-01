from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from ..models import Activity, Classroom, Enrollment, Grade, Module
from ..serializers.activity_serializers import ActivitySerializer
from ..serializers.grade_serializers import GradeSerializer

User = get_user_model()


class StudentClassroomDetailTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.professor = User.objects.create_user(
            email="professor@teste.com",
            password="123456",
            nome="Professor Teste",
            role="professor",
        )
        self.student = User.objects.create_user(
            email="aluno@teste.com",
            password="123456",
            nome="Aluno Teste",
            role="aluno",
        )
        self.classroom = Classroom.objects.create(
            professor=self.professor,
            nome="Turma de Python",
            descricao="Aprendendo Python.",
            codigo_acesso="ABC12345",
            criterios_avaliacao="Tarefas e prova.",
            regras="Entrar no horário.",
            ativo=True,
        )
        Enrollment.objects.create(
            aluno=self.student, turma=self.classroom, ativo=True)

    def test_student_can_view_classroom_detail_with_basic_data(self):
        self.client.force_authenticate(user=self.student)
        url = reverse("classrooms-detail", args=[self.classroom.id])

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], self.classroom.id)
        self.assertEqual(response.data["nome"], "Turma de Python")
        self.assertEqual(response.data["descricao"], "Aprendendo Python.")
        self.assertEqual(response.data["professor"]["nome"], "Professor Teste")
        self.assertEqual(response.data["numero_alunos"], 1)


class ActivitySerializerTests(TestCase):
    def setUp(self):
        self.professor = User.objects.create_user(
            email="professor_atividade@teste.com",
            password="123456",
            nome="Professor Atividade",
            role="professor",
        )
        self.classroom = Classroom.objects.create(
            professor=self.professor,
            nome="Turma de Atividades",
            descricao="Turma para testar atividades.",
            codigo_acesso="ATV12345",
            criterios_avaliacao="Teste.",
            regras="Regra de teste.",
            ativo=True,
        )
        self.module = Module.objects.create(
            turma=self.classroom,
            nome="Unidade 1",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
        )
        self.activity = Activity.objects.create(
            turma=self.classroom,
            modulo=self.module,
            titulo="Atividade 1",
            descricao="Descreva sua resposta.",
            tipo=Activity.TIPO_TRABALHO,
            peso=Decimal("10.00"),
            data_entrega="2026-09-15",
            ativo=True,
        )

    def test_activity_serializer_returns_expected_fields(self):
        serializer = ActivitySerializer(instance=self.activity)

        self.assertEqual(serializer.data["titulo"], "Atividade 1")
        self.assertEqual(serializer.data["tipo"], "trabalho")
        self.assertEqual(serializer.data["turma"], self.classroom.id)
        self.assertEqual(serializer.data["modulo"], self.module.id)
        self.assertEqual(serializer.data["peso"], "10.00")
        self.assertEqual(serializer.data["pontuada"], True)
        self.assertEqual(serializer.data["publicado"], False)
        self.assertEqual(serializer.data["ativo"], True)


class GradeSerializerTests(TestCase):
    def setUp(self):
        self.professor = User.objects.create_user(
            email="professor_nota@teste.com",
            password="123456",
            nome="Professor Nota",
            role="professor",
        )
        self.student = User.objects.create_user(
            email="aluno_nota@teste.com",
            password="123456",
            nome="Aluno Nota",
            role="aluno",
        )
        self.classroom = Classroom.objects.create(
            professor=self.professor,
            nome="Turma de Notas",
            descricao="Turma para testar notas.",
            codigo_acesso="NOTA98765",
            criterios_avaliacao="Avaliação.",
            regras="Regra de notas.",
            ativo=True,
        )
        Enrollment.objects.create(
            aluno=self.student,
            turma=self.classroom,
            ativo=True,
        )
        self.module = Module.objects.create(
            turma=self.classroom,
            nome="Unidade 1",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
        )
        self.activity = Activity.objects.create(
            turma=self.classroom,
            modulo=self.module,
            titulo="Atividade de nota",
            descricao="Entregar a resposta.",
            tipo=Activity.TIPO_TRABALHO,
            peso=Decimal("10.00"),
            data_entrega="2026-09-25",
            ativo=True,
        )
        self.grade = Grade.objects.create(
            aluno=self.student,
            turma=self.classroom,
            atividade=self.activity,
            valor=9.5,
            observacao="Muito bom.",
            ativo=True,
        )

    def test_grade_serializer_returns_expected_fields(self):
        serializer = GradeSerializer(instance=self.grade)

        self.assertEqual(serializer.data["valor"], "9.50")
        self.assertEqual(serializer.data["aluno"], self.student.id)
        self.assertEqual(serializer.data["turma"], self.classroom.id)
        self.assertEqual(serializer.data["atividade"], self.activity.id)


class ProfessorClassroomDeleteTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.professor = User.objects.create_user(
            email="professor_delete_turma@teste.com",
            password="12345678",
            nome="Professor Deletar Turma",
            role="professor",
        )
        self.student = User.objects.create_user(
            email="aluno_delete_turma@teste.com",
            password="12345678",
            nome="Aluno Deletar Turma",
            role="aluno",
        )
        self.classroom = Classroom.objects.create(
            professor=self.professor,
            nome="Turma para deletar",
            descricao="Turma de teste para exclusão.",
            codigo_acesso="DEL12345",
            criterios_avaliacao="Avaliação de teste.",
            regras="Regra de teste.",
            ativo=True,
        )
        Enrollment.objects.create(
            aluno=self.student,
            turma=self.classroom,
            ativo=True,
        )

    def test_professor_can_delete_classroom(self):
        self.client.force_authenticate(user=self.professor)
        url = reverse("classrooms-professor-detail", args=[self.classroom.id])

        response = self.client.delete(url)

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Classroom.objects.filter(id=self.classroom.id).exists())


class ClassroomActivityViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.professor = User.objects.create_user(
            email="professor_atividades@teste.com",
            password="123456",
            nome="Professor Atividades",
            role="professor",
        )
        self.student = User.objects.create_user(
            email="aluno_atividades@teste.com",
            password="123456",
            nome="Aluno Atividades",
            role="aluno",
        )
        self.classroom = Classroom.objects.create(
            professor=self.professor,
            nome="Turma de Atividades",
            descricao="Atividades do aluno.",
            codigo_acesso="ACT45678",
            criterios_avaliacao="Participação.",
            regras="Sem atraso.",
            ativo=True,
        )
        Enrollment.objects.create(
            aluno=self.student,
            turma=self.classroom,
            ativo=True,
        )
        self.module = Module.objects.create(
            turma=self.classroom,
            nome="Unidade 1",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
        )
        self.activity = Activity.objects.create(
            turma=self.classroom,
            modulo=self.module,
            titulo="Atividade inicial",
            descricao="Entregar no prazo.",
            tipo=Activity.TIPO_TRABALHO,
            peso=Decimal("4.00"),
            data_entrega="2026-09-20",
            publicado=True,
            ativo=True,
        )

    def test_professor_can_create_activity_for_classroom(self):
        self.client.force_authenticate(user=self.professor)
        url = reverse("classrooms-professor-activities",
                      args=[self.classroom.id])

        response = self.client.post(
            url,
            {
                "modulo": self.module.id,
                "titulo": "Nova atividade",
                "descricao": "Fazer os exercícios.",
                "tipo": "trabalho",
                "peso": "5",
                "data_entrega": "2026-09-25",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.data["titulo"], "Nova atividade")
        self.assertEqual(response.data["turma"], self.classroom.id)
        self.assertEqual(response.data["peso"], "5.00")

    def test_student_can_list_activities_for_classroom(self):
        self.client.force_authenticate(user=self.student)
        url = reverse("classrooms-student-activities",
                      args=[self.classroom.id])

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["titulo"], "Atividade inicial")


class ClassroomGradeViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.professor = User.objects.create_user(
            email="professor_notas@teste.com",
            password="123456",
            nome="Professor Notas",
            role="professor",
        )
        self.student = User.objects.create_user(
            email="aluno_notas@teste.com",
            password="123456",
            nome="Aluno Notas",
            role="aluno",
        )
        self.classroom = Classroom.objects.create(
            professor=self.professor,
            nome="Turma de Notas",
            descricao="Turma para notas.",
            codigo_acesso="NOTA1234",
            criterios_avaliacao="Avaliação por prova.",
            regras="Regra de notas.",
            ativo=True,
        )
        Enrollment.objects.create(
            aluno=self.student,
            turma=self.classroom,
            ativo=True,
        )
        self.module = Module.objects.create(
            turma=self.classroom,
            nome="Unidade 1",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
        )
        self.activity = Activity.objects.create(
            turma=self.classroom,
            modulo=self.module,
            titulo="Prova 1",
            descricao="Prova do módulo.",
            tipo=Activity.TIPO_PROVA,
            peso=Decimal("10.00"),
            data_entrega="2026-09-30",
            ativo=True,
        )

    def test_professor_can_create_grade_for_student(self):
        self.client.force_authenticate(user=self.professor)
        url = reverse("classrooms-professor-grades", args=[self.classroom.id])

        response = self.client.post(
            url,
            {
                "aluno": self.student.id,
                "atividade": self.activity.id,
                "valor": 9.5,
                "observacao": "Excelente desempenho.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["valor"], "9.50")
        self.assertEqual(response.data["aluno"], self.student.id)

    def test_student_can_list_own_grades_for_classroom(self):
        Grade.objects.create(
            aluno=self.student,
            turma=self.classroom,
            atividade=self.activity,
            valor=8.5,
            observacao="Boa nota.",
            ativo=True,
        )

        self.client.force_authenticate(user=self.student)
        url = reverse("classrooms-student-grades", args=[self.classroom.id])

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["valor"], "8.50")
