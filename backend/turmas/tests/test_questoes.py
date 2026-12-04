from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from ..models import Activity, ActivityQuestion, Classroom, Module, Question
from ..serializers.question_serializers import (
    ActivityCreateComQuestoesSerializer,
    QuestionNestedSerializer,
    QuestionParaResponderSerializer,
    QuestionSerializer,
)
from ..services_atividades import publicar_atividade
from ..services_questoes import (
    adicionar_questao_atividade,
    atualizar_questao,
    criar_questao,
    desativar_questao,
    montar_pool_sorteio,
    montar_questoes_fixas,
    remover_questao_atividade,
    validar_publicacao_questoes,
)
from ..filters import QuestionFilter


class ServicosQuestoesTestCase(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model

        user_model = get_user_model()
        self.professor = user_model.objects.create_user(
            email="professor-questoes@example.com",
            password="senha",
            nome="Professor Questões",
            role="professor",
        )
        self.turma = Classroom.objects.create(
            professor=self.professor,
            nome="Turma questões",
            codigo_acesso="QUEST001",
        )
        self.modulo = Module.objects.create(
            turma=self.turma,
            nome="Módulo questões",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
            ativo=True,
        )
        self.atividade = Activity.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            titulo="Lista",
            tipo=Activity.TIPO_LISTA,
            pontuada=False,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.professor)

    def dados_questao(self, **alteracoes):
        dados = {
            "enunciado": "Quanto é 2 + 2?",
            "alternativa_a": "3",
            "alternativa_b": "4",
            "alternativa_c": "",
            "alternativa_d": "",
            "alternativa_e": "",
            "resposta_correta": "4",
            "justificativa": "A soma é 4.",
            "dificuldade": Question.DIFICULDADE_FACIL,
            "no_banco": True,
        }
        dados.update(alteracoes)
        return dados

    def test_criar_atualizar_desativar_e_validar_alternativas(self):
        questao = criar_questao(
            self.turma, self.modulo, self.dados_questao())
        self.assertTrue(questao.ativo)

        questao = atualizar_questao(
            questao,
            {"enunciado": "Quanto é 3 + 3?", "resposta_correta": "6",
             "alternativa_a": "5", "alternativa_b": "6"},
        )
        self.assertEqual(questao.enunciado, "Quanto é 3 + 3?")

        questao = desativar_questao(questao)
        self.assertFalse(questao.ativo)

        with self.assertRaises(ValidationError):
            criar_questao(
                self.turma,
                self.modulo,
                self.dados_questao(alternativa_b="3"),
            )

        with self.assertRaises(ValidationError):
            criar_questao(
                self.turma,
                self.modulo,
                self.dados_questao(
                    alternativa_b="6",
                    alternativa_c="7",
                    alternativa_d="",
                    alternativa_e="8",
                ),
            )

        with self.assertRaises(ValidationError):
            criar_questao(
                self.turma,
                self.modulo,
                self.dados_questao(resposta_correta="Resposta inexistente"),
            )

        questao_com_espacos = criar_questao(
            self.turma,
            self.modulo,
            self.dados_questao(resposta_correta=" 4 "),
        )
        self.assertEqual(questao_com_espacos.resposta_correta, "4")

    def test_montagem_fixa_pool_e_publicacao(self):
        questoes = [
            criar_questao(
                self.turma,
                self.modulo,
                self.dados_questao(
                    enunciado=f"Questão {indice}",
                    alternativa_a=f"A{indice}",
                    alternativa_b=f"B{indice}",
                    resposta_correta=f"B{indice}",
                ),
            )
            for indice in range(1, 4)
        ]

        vinculos = montar_questoes_fixas(self.atividade, questoes)
        self.assertEqual(
            [vinculo.ordem for vinculo in vinculos],
            [1, 2, 3],
        )
        self.assertTrue(validar_publicacao_questoes(self.atividade))

        pool = montar_pool_sorteio(
            self.atividade,
            questoes,
            quantidade=2,
        )
        self.assertEqual(self.atividade.quantidade_sorteio, 2)
        self.assertEqual(len(pool), 3)
        self.assertTrue(validar_publicacao_questoes(self.atividade))

    def test_serializers_de_questoes_e_resposta(self):
        dados = self.dados_questao()
        dados["modulo"] = self.modulo.pk

        serializer = QuestionSerializer(
            data=dados,
            context={"turma": self.turma},
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

        questao = serializer.save(modulo=self.modulo)
        self.assertEqual(
            questao.resposta_correta,
            "4",
        )

        resposta = QuestionParaResponderSerializer(questao)
        self.assertNotIn("resposta_correta", resposta.data)
        self.assertNotIn("justificativa", resposta.data)

        serializer = QuestionNestedSerializer(
            data={
                "enunciado": "2 x 2",
                "alternativa_a": "4",
                "alternativa_b": "5",
                "resposta_correta": "4",
            }
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_criacao_combinada_cria_atividade_e_questoes(self):
        serializer = ActivityCreateComQuestoesSerializer(
            data={
                "modulo": self.modulo.pk,
                "titulo": "Prova combinada",
                "tipo": Activity.TIPO_PROVA,
                "pontuada": True,
                "peso": "3",
                "data_entrega": "2030-01-31",
                "quantidade_sorteio": 1,
                "questoes": [
                    {
                        "enunciado": "Pergunta 1",
                        "alternativa_a": "A",
                        "alternativa_b": "B",
                        "resposta_correta": "A",
                        "no_banco": True,
                    },
                    {
                        "enunciado": "Pergunta 2",
                        "alternativa_a": "C",
                        "alternativa_b": "D",
                        "resposta_correta": "D",
                        "no_banco": True,
                    },
                ],
            },
            context={"turma": self.turma},
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

        atividade = serializer.save()
        self.assertEqual(
            atividade.atividade_questoes.count(),
            2,
        )
        self.assertEqual(atividade.quantidade_sorteio, 1)
        self.assertTrue(
            atividade.questoes_criadas.filter(no_banco=True).count() == 2
        )

    def test_filtro_de_questoes_por_modulo_dificuldade_e_busca(self):
        questao_facil = criar_questao(
            self.turma,
            self.modulo,
            self.dados_questao(enunciado="Soma simples"),
        )
        criar_questao(
            self.turma,
            self.modulo,
            self.dados_questao(
                enunciado="Multiplicação avançada",
                dificuldade=Question.DIFICULDADE_DIFICIL,
                alternativa_a="10",
                alternativa_b="20",
                resposta_correta="20",
            ),
        )

        filtro_modulo = QuestionFilter(
            {"modulo": self.modulo.pk},
            queryset=Question.objects.filter(turma=self.turma),
        )
        self.assertTrue(filtro_modulo.is_valid())
        self.assertEqual(filtro_modulo.qs.count(), 2)

        filtro_dificuldade = QuestionFilter(
            {"dificuldade": Question.DIFICULDADE_FACIL},
            queryset=Question.objects.filter(turma=self.turma),
        )
        self.assertTrue(filtro_dificuldade.is_valid())
        self.assertIn(
            questao_facil,
            filtro_dificuldade.qs,
        )

        filtro_busca = QuestionFilter(
            {"busca": "Soma"},
            queryset=Question.objects.filter(turma=self.turma),
        )
        self.assertTrue(filtro_busca.is_valid())
        self.assertEqual(filtro_busca.qs.count(), 1)

    def test_adicionar_remover_e_bloquear_questoes_da_atividade(self):
        questao = criar_questao(
            self.turma,
            self.modulo,
            self.dados_questao(),
        )

        vinculo = adicionar_questao_atividade(
            self.atividade,
            questao,
            ordem=1,
        )
        self.assertEqual(vinculo.ordem, 1)

        remover_questao_atividade(self.atividade, questao)
        self.assertFalse(
            ActivityQuestion.objects.filter(
                atividade=self.atividade,
                questao=questao,
            ).exists()
        )

        adicionar_questao_atividade(self.atividade, questao)
        self.atividade.publicado = True
        self.atividade.save(update_fields=["publicado"])

        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            remover_questao_atividade(self.atividade, questao)

    def test_urls_de_questoes_resolvem_e_criam_vinculam_removem(self):
        url_questoes = reverse(
            "classrooms-professor-module-questions",
            args=[self.turma.pk, self.modulo.pk],
        )
        response = self.client.post(
            url_questoes,
            self.dados_questao(),
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        questao_id = response.data["id"]

        url_detalhe = reverse(
            "classrooms-professor-module-question-detail",
            args=[self.turma.pk, self.modulo.pk, questao_id],
        )
        response = self.client.patch(
            url_detalhe,
            {"enunciado": "Questão atualizada"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)

        url_atividade = reverse(
            "classrooms-professor-activity-questions",
            args=[self.turma.pk, self.atividade.pk],
        )
        response = self.client.post(
            url_atividade,
            {"questao_id": questao_id},
            format="json",
        )
        self.assertEqual(response.status_code, 201)

        response = self.client.delete(
            url_atividade,
            {"questao_id": questao_id},
            format="json",
        )
        self.assertEqual(response.status_code, 204)

    def test_questao_em_uso_publicado_nao_pode_ser_editada(self):
        questao = criar_questao(
            self.turma,
            self.modulo,
            self.dados_questao(),
        )
        adicionar_questao_atividade(self.atividade, questao)
        self.atividade.publicado = True
        self.atividade.save(update_fields=["publicado"])

        with self.assertRaises(ValidationError):
            atualizar_questao(
                questao,
                {"enunciado": "Enunciado alterado após publicação"},
            )

    def test_lista_usa_banco_e_prova_respeita_no_banco(self):
        atividade_lista = Activity.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            titulo="Lista com questões",
            tipo=Activity.TIPO_LISTA,
            pontuada=False,
        )
        questao_lista = criar_questao(
            self.turma,
            self.modulo,
            {
                **self.dados_questao(),
                "atividade_origem": atividade_lista,
                "no_banco": False,
            },
        )
        self.assertTrue(questao_lista.no_banco)

        atividade_prova = Activity.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            titulo="Prova",
            tipo=Activity.TIPO_PROVA,
            pontuada=True,
            peso="3",
            data_entrega="2030-01-31",
        )
        questao_prova_fora = criar_questao(
            self.turma,
            self.modulo,
            {
                **self.dados_questao(enunciado="Questão fora do banco"),
                "atividade_origem": atividade_prova,
                "no_banco": False,
            },
        )
        questao_prova_banco = criar_questao(
            self.turma,
            self.modulo,
            {
                **self.dados_questao(
                    enunciado="Questão marcada para o banco",
                    alternativa_a="A",
                    alternativa_b="B",
                    resposta_correta="B",
                ),
                "atividade_origem": atividade_prova,
                "no_banco": True,
            },
        )
        self.assertFalse(questao_prova_fora.no_banco)
        self.assertTrue(questao_prova_banco.no_banco)

    def test_validacao_de_pool_rejeita_quantidade_e_pool_insuficientes(self):
        questao = criar_questao(
            self.turma,
            self.modulo,
            self.dados_questao(),
        )

        with self.assertRaises(ValidationError):
            montar_pool_sorteio(
                self.atividade,
                [questao],
                quantidade=0,
            )

        with self.assertRaises(ValidationError):
            montar_pool_sorteio(
                self.atividade,
                [questao],
                quantidade=2,
            )

    def test_listagem_global_de_questoes_do_professor(self):
        from django.contrib.auth import get_user_model

        criar_questao(self.turma, self.modulo, self.dados_questao())
        outro = get_user_model().objects.create_user(
            email="outro-questoes@example.com",
            password="senha",
            nome="Outro Professor",
            role="professor",
        )
        turma_outro = Classroom.objects.create(
            professor=outro,
            nome="Outra turma",
            codigo_acesso="QUEST002",
        )
        modulo_outro = Module.objects.create(
            turma=turma_outro,
            nome="Outro módulo",
            ordem=1,
            modo_distribuicao=Module.DISTRIBUICAO_LIVRE,
            ativo=True,
        )
        criar_questao(turma_outro, modulo_outro,
                      self.dados_questao(enunciado="Questão alheia"))

        url = reverse("professor-questions")
        resposta = self.client.get(url)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["count"], 1)
        item = resposta.data["results"][0]
        self.assertEqual(item["turma_nome"], "Turma questões")
        self.assertEqual(item["modulo_nome"], "Módulo questões")

        resposta = self.client.get(url, {"turma": self.turma.id, "busca": "2 + 2"})
        self.assertEqual(resposta.data["count"], 1)

        resposta = self.client.get(url, {"turma": turma_outro.id})
        self.assertEqual(resposta.data["count"], 0)

    def test_publicar_prova_exige_questoes_validas(self):
        prova = Activity.objects.create(
            turma=self.turma,
            modulo=self.modulo,
            titulo="Prova publicável",
            tipo=Activity.TIPO_PROVA,
            pontuada=True,
            peso=2,
            data_entrega="2030-01-31",
        )
        with self.assertRaises(ValidationError):
            publicar_atividade(prova)

        questao = criar_questao(
            self.turma,
            self.modulo,
            self.dados_questao(no_banco=True),
        )
        montar_questoes_fixas(prova, [questao])

        prova = publicar_atividade(prova)
        self.assertTrue(prova.publicado)
