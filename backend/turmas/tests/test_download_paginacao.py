import tempfile
from unittest import mock
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from ..models import (
    Activity,
    Classroom,
    Enrollment,
    Module,
    Submission,
)
from ..services_entregas import entregar_trabalho


User = get_user_model()


class DownloadPaginacaoTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.professor = User.objects.create_user(
            email="professor.download@example.com",
            password="Senha@123",
            nome="Professor Download",
            role="professor",
        )
        self.outro_professor = User.objects.create_user(
            email="outro.professor.download@example.com",
            password="Senha@123",
            nome="Outro Professor Download",
            role="professor",
        )
        self.aluno = User.objects.create_user(
            email="aluno.download@example.com",
            password="Senha@123",
            nome="Aluno Download",
            role="aluno",
        )
        self.outro_aluno = User.objects.create_user(
            email="outro.aluno.download@example.com",
            password="Senha@123",
            nome="Outro Aluno Download",
            role="aluno",
        )
        self.turma = Classroom.objects.create(
            professor=self.professor,
            nome="Turma Download",
            codigo_acesso="DOWN00001",
            ativo=True,
        )
        self.outra_turma = Classroom.objects.create(
            professor=self.outro_professor,
            nome="Outra Turma Download",
            codigo_acesso="DOWN00002",
            ativo=True,
        )
        Enrollment.objects.create(
            aluno=self.aluno,
            turma=self.turma,
            ativo=True,
        )
        self.modulo = Module.objects.create(
            turma=self.turma,
            nome="Unidade Download",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
            ativo=True,
        )
        self.atividade = Activity.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            titulo="Trabalho Download",
            tipo=Activity.TIPO_TRABALHO,
            pontuada=True,
            peso=Decimal("10.00"),
            data_entrega=timezone.localdate() + timedelta(days=5),
            publicado=True,
            ativo=True,
        )

        pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(pasta.cleanup)
        self.storage = FileSystemStorage(location=pasta.name)
        campo = Submission._meta.get_field("arquivo")
        patcher = mock.patch.object(
            campo,
            "storage",
            self.storage,
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def autenticar(self, usuario):
        self.client.force_authenticate(user=usuario)

    def criar_entrega(self):
        arquivo = SimpleUploadedFile(
            "entrega.pdf",
            b"%PDF-1.4 entrega privada",
            content_type="application/pdf",
        )
        return entregar_trabalho(
            self.atividade,
            self.aluno,
            arquivo=arquivo,
        )

    def url_download(self, entrega):
        return reverse(
            "classrooms-student-activity-submission-download",
            args=[self.turma.pk, self.atividade.pk, entrega.pk],
        )

    def test_aluno_dono_baixa_a_propria_entrega(self):
        entrega = self.criar_entrega()
        self.autenticar(self.aluno)
        response = self.client.get(self.url_download(entrega))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            b"".join(response.streaming_content),
            b"%PDF-1.4 entrega privada",
        )
        response.close()
        self.assertTrue(
            response["Content-Disposition"].startswith("attachment")
        )

    def test_professor_da_turma_baixa_entrega(self):
        entrega = self.criar_entrega()
        self.autenticar(self.professor)
        response = self.client.get(self.url_download(entrega))

        self.assertEqual(response.status_code, 200)
        response.close()

    def test_arquivo_inexistente_retorna_404(self):
        entrega = self.criar_entrega()
        self.storage.delete(entrega.arquivo.name)
        self.autenticar(self.aluno)

        response = self.client.get(self.url_download(entrega))
        self.assertEqual(response.status_code, 404)

    def test_outros_perfis_nao_baixam_entrega(self):
        entrega = self.criar_entrega()
        url = self.url_download(entrega)

        self.autenticar(self.outro_aluno)
        self.assertEqual(self.client.get(url).status_code, 404)

        self.autenticar(self.outro_professor)
        self.assertEqual(self.client.get(url).status_code, 404)

        self.client.force_authenticate(user=None)
        self.assertIn(
            self.client.get(url).status_code,
            (401, 403),
        )

    def test_listas_de_modulos_questoes_atividades_e_entregas_sao_paginadas(self):
        self.autenticar(self.professor)

        urls = [
            reverse(
                "classrooms-professor-modules",
                args=[self.turma.pk],
            ),
            reverse(
                "classrooms-professor-module-questions",
                args=[self.turma.pk, self.modulo.pk],
            ),
            reverse(
                "classrooms-professor-activities",
                args=[self.turma.pk],
            ),
            reverse(
                "classrooms-professor-activity-submissions",
                args=[self.turma.pk, self.atividade.pk],
            ),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertIn("count", response.data)
                self.assertIn("results", response.data)

    def test_contrato_do_frontend_deve_ler_results_nas_listas(self):
        self.autenticar(self.professor)
        response = self.client.get(
            reverse(
                "classrooms-professor-modules",
                args=[self.turma.pk],
            )
        )
        self.assertIsInstance(response.data, dict)
        self.assertIn("results", response.data)
        self.assertNotIn("turma", response.data)
