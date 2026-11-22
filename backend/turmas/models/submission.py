from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from ..storage import armazenamento_privado, caminho_entrega
from .activity import Activity
from .question import Question


# Representa uma tentativa de entrega de uma atividade feita por um aluno.
class Submission(models.Model):
    STATUS_EM_ANDAMENTO = "em_andamento"
    STATUS_ENTREGUE = "entregue"
    STATUS_CHOICES = [
        (STATUS_EM_ANDAMENTO, "Em andamento"),
        (STATUS_ENTREGUE, "Entregue"),
    ]

    DECISAO_NAO_DECIDIDA = None
    DECISAO_PENDENTE = "pendente"
    DECISAO_ACEITA = "aceita"
    DECISAO_RECUSADA = "recusada"
    DECISAO_ATRASO_CHOICES = [
        (DECISAO_PENDENTE, "Pendente"),
        (DECISAO_ACEITA, "Aceita"),
        (DECISAO_RECUSADA, "Recusada"),
    ]

    atividade = models.ForeignKey(
        Activity,
        on_delete=models.PROTECT,
        related_name="entregas",
    )
    aluno = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="entregas",
        limit_choices_to={"role": "aluno"},
    )
    tentativa = models.PositiveIntegerField()
    status = models.CharField(
        max_length=15,
        choices=STATUS_CHOICES,
        default=STATUS_EM_ANDAMENTO,
    )
    iniciada_em = models.DateTimeField(default=timezone.now)
    entregue_em = models.DateTimeField(blank=True, null=True)
    atrasada = models.BooleanField(default=False)
    decisao_atraso = models.CharField(
        max_length=10,
        choices=DECISAO_ATRASO_CHOICES,
        blank=True,
        null=True,
    )
    arquivo = models.FileField(
        upload_to=caminho_entrega,
        storage=armazenamento_privado,
        blank=True,
        null=True,
    )
    texto = models.TextField(blank=True, default="")
    revisao_solicitada = models.BooleanField(default=False)
    feedback = models.TextField(blank=True, default="")
    revisado_em = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "submissions"
        ordering = ["-iniciada_em", "-tentativa"]
        constraints = [
            models.UniqueConstraint(
                fields=["atividade", "aluno", "tentativa"],
                name="unique_submission_attempt",
            ),
        ]
        indexes = [
            models.Index(
                fields=["atividade", "aluno"],
                name="submission_atividade_aluno_idx",
            ),
        ]

    def __str__(self):
        return f"{self.atividade.titulo} - {self.aluno.nome} - tentativa {self.tentativa}"

    def clean(self):
        if self.tentativa is not None and self.tentativa < 1:
            raise ValidationError("A tentativa deve ser maior que zero.")

        if self.status == self.STATUS_ENTREGUE and self.entregue_em is None:
            raise ValidationError(
                "Uma entrega concluída deve possuir a data de entrega.")

        if self.status == self.STATUS_EM_ANDAMENTO and self.entregue_em is not None:
            raise ValidationError(
                "Uma tentativa em andamento não pode possuir data de entrega.")

        if self.atividade_id and self.aluno_id:
            if self.aluno.role != "aluno":
                raise ValidationError("Só alunos podem ter entregas.")
            if not self.atividade.turma.enrollments.filter(
                aluno=self.aluno,
                ativo=True,
            ).exists():
                raise ValidationError(
                    "O aluno não está matriculado na turma da atividade.")

        if self.revisao_solicitada and self.revisado_em is not None:
            raise ValidationError(
                "Uma revisão solicitada não pode estar simultaneamente concluída.")


# Vincula uma questão da atividade à tentativa e guarda a resposta do aluno.
class SubmissionAnswer(models.Model):
    submission = models.ForeignKey(
        Submission,
        on_delete=models.CASCADE,
        related_name="respostas",
    )
    questao = models.ForeignKey(
        Question,
        on_delete=models.PROTECT,
        related_name="respostas_entrega",
    )
    ordem = models.PositiveIntegerField()
    alternativas_ordem = models.JSONField(default=list)
    resposta_marcada = models.TextField(blank=True, default="")
    correta = models.BooleanField(blank=True, null=True)

    class Meta:
        db_table = "submission_answers"
        ordering = ["ordem"]
        constraints = [
            models.UniqueConstraint(
                fields=["submission", "questao"],
                name="unique_submission_answer_question",
            ),
            models.UniqueConstraint(
                fields=["submission", "ordem"],
                name="unique_submission_answer_order",
            ),
        ]

    def __str__(self):
        return f"{self.submission_id} - questão {self.ordem}"

    def clean(self):
        if self.ordem is not None and self.ordem < 1:
            raise ValidationError("A ordem da questão deve ser maior que zero.")

        if not isinstance(self.alternativas_ordem, list):
            raise ValidationError(
                "As alternativas embaralhadas devem estar em uma lista.")

        letras_validas = set("ABCDE")
        letras = self.alternativas_ordem
        if (
            not letras
            or len(letras) != len(set(letras))
            or any(not isinstance(letra, str) or letra not in letras_validas for letra in letras)
            or not set(letras).issubset(letras_validas)
        ):
            raise ValidationError(
                "O embaralhamento deve conter letras únicas de A a E.")

        if self.submission_id and self.questao_id:
            if self.submission.atividade.turma_id != self.questao.turma_id:
                raise ValidationError(
                    "A questão não pertence à turma da entrega.")

        if self.resposta_marcada:
            alternativas = self.questao.alternativas()
            if self.resposta_marcada not in alternativas:
                raise ValidationError(
                    "A resposta marcada deve ser exatamente uma alternativa da questão.")


# Representa um prazo individual concedido pelo professor a um aluno em uma atividade.
class PrazoIndividual(models.Model):
    atividade = models.ForeignKey(
        Activity,
        on_delete=models.PROTECT,
        related_name="prazos_individuais",
    )
    aluno = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="prazos_individuais",
        limit_choices_to={"role": "aluno"},
    )
    nova_data_entrega = models.DateField()
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="prazos_individuais_criados",
        limit_choices_to={"role": "professor"},
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "individual_deadlines"
        ordering = ["nova_data_entrega", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["atividade", "aluno"],
                name="unique_individual_deadline",
            ),
        ]

    def __str__(self):
        return f"{self.atividade.titulo} - {self.aluno.nome} - {self.nova_data_entrega}"

    def clean(self):
        if self.nova_data_entrega is None:
            raise ValidationError("Informe a nova data de entrega.")

        if self.atividade_id and self.aluno_id:
            if self.aluno.role != "aluno":
                raise ValidationError("O prazo individual deve ser atribuído a um aluno.")
            if not self.atividade.turma.enrollments.filter(
                aluno=self.aluno,
                ativo=True,
            ).exists():
                raise ValidationError(
                    "O aluno não está matriculado na turma da atividade.")

        if self.atividade_id and self.criado_por_id:
            if self.criado_por.role != "professor":
                raise ValidationError("O prazo deve ser criado por um professor.")
            if self.atividade.turma.professor_id != self.criado_por_id:
                raise ValidationError(
                    "O professor não é proprietário da turma da atividade.")
