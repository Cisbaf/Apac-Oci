"""T-051 — a migration 0033: a OCI 0904010031 passa a aceitar o que o programa aceita.

A prova que importa não é "a linha foi gravada", é o veredito. A regra PMAE é
cobrada pelo domínio (a mesma que a API usa); o grupo "ao menos 1 de" é cobrado
pelo formulário (T-040) e se prova no jest, com o mesmo formato que o
serializer devolve — aqui se confere que o serializer entrega o grupo.
"""
import importlib

from django.apps import apps
from django.test import TestCase

from apac_core.domain.services import pmae
from procedure.models import (
    ProcedureModel, ProcedureRequirementGroup, ProcedureSecondary,
)
from procedure.serializers import ProcedureSerializer

migracao = importlib.import_module(
    "procedure.migrations.0033_oci_0904010031_alinhada_ao_sigtap_202610"
)

LARINGO, VIDEO, CONSULTA, TELE = "0209040025", "0209040041", "0301010072", "0301010307"


def cadastro_como_estava_em_producao(com_teleconsulta=True):
    """O que o servidor mostrava em 03/12: endoscopias obrigatórias, só a consulta."""
    principal = ProcedureModel.objects.create(code="0904010031", name="OCI nasofaringe", pmae=True)
    filhos = {
        LARINGO: ProcedureModel.objects.create(code=LARINGO, name="LARINGOSCOPIA"),
        VIDEO: ProcedureModel.objects.create(code=VIDEO, name="VIDEOLARINGOSCOPIA"),
        CONSULTA: ProcedureModel.objects.create(code=CONSULTA, name="CONSULTA"),
    }
    if com_teleconsulta:
        filhos[TELE] = ProcedureModel.objects.create(code=TELE, name="TELECONSULTA")
    ProcedureSecondary.objects.create(parent=principal, child=filhos[LARINGO], mandatory=True, max_quantity=1)
    ProcedureSecondary.objects.create(parent=principal, child=filhos[VIDEO], mandatory=True, max_quantity=1)
    ProcedureSecondary.objects.create(parent=principal, child=filhos[CONSULTA], mandatory=False, max_quantity=2)
    return principal, filhos


def papeis(principal):
    return {
        link.child.code: (link.mandatory, link.max_quantity)
        for link in ProcedureSecondary.objects.filter(parent=principal).select_related("child")
    }


class Migracao0033Tests(TestCase):
    def test_aplica_os_tres_ajustes(self):
        principal, _ = cadastro_como_estava_em_producao()
        migracao.aplicar(apps, None)

        self.assertEqual(
            papeis(principal),
            {LARINGO: (False, 1), VIDEO: (False, 1), CONSULTA: (False, 2), TELE: (False, 2)},
        )
        (grupo,) = ProcedureRequirementGroup.objects.filter(principal=principal)
        self.assertEqual(grupo.minimum, 1)
        self.assertEqual({m.code for m in grupo.members.all()}, {LARINGO, VIDEO})

    def test_serializer_entrega_o_grupo_com_os_ids_das_endoscopias(self):
        principal, filhos = cadastro_como_estava_em_producao()
        migracao.aplicar(apps, None)

        dados = ProcedureSerializer(principal).data
        (grupo,) = dados["requirement_groups"]
        self.assertEqual(grupo["minimum"], 1)
        self.assertEqual(set(grupo["member_ids"]), {filhos[LARINGO].pk, filhos[VIDEO].pk})

    def test_pmae_aceita_consulta_ou_teleconsulta_com_uma_endoscopia(self):
        principal, _ = cadastro_como_estava_em_producao()
        migracao.aplicar(apps, None)
        entidade = principal.to_entity()

        for marcados in ((LARINGO, CONSULTA), (VIDEO, TELE), (LARINGO, VIDEO, CONSULTA)):
            with self.subTest(marcados=marcados):
                self.assertIsNone(pmae.verificar(entidade, marcados))

    def test_pmae_continua_recusando_pacote_sem_consulta_ou_curto_demais(self):
        principal, _ = cadastro_como_estava_em_producao()
        migracao.aplicar(apps, None)
        entidade = principal.to_entity()

        self.assertIsNotNone(pmae.verificar(entidade, (LARINGO, VIDEO)))
        self.assertIsNotNone(pmae.verificar(entidade, (CONSULTA,)))

    def test_aplicar_duas_vezes_nao_duplica(self):
        principal, _ = cadastro_como_estava_em_producao()
        migracao.aplicar(apps, None)
        migracao.aplicar(apps, None)

        self.assertEqual(ProcedureRequirementGroup.objects.filter(principal=principal).count(), 1)
        self.assertEqual(ProcedureSecondary.objects.filter(parent=principal).count(), 4)

    def test_reverter_volta_ao_estado_de_antes(self):
        principal, _ = cadastro_como_estava_em_producao()
        migracao.aplicar(apps, None)
        migracao.reverter(apps, None)

        self.assertEqual(
            papeis(principal), {LARINGO: (True, 1), VIDEO: (True, 1), CONSULTA: (False, 2)}
        )
        self.assertFalse(ProcedureRequirementGroup.objects.filter(principal=principal).exists())

    def test_teleconsulta_duplicada_usa_a_mais_usada_como_secundaria(self):
        """Em produção há dois registros do código; a migration não pode sortear."""
        principal, filhos = cadastro_como_estava_em_producao()
        usual = filhos[TELE]
        outra = ProcedureModel.objects.create(code=TELE, name="TELECONSULTA NA ATENÇÃO")
        # a "outra" é mais nova (id maior) e menos usada: a usual sustenta outra OCI
        outra_oci = ProcedureModel.objects.create(code="0901010014", name="OCI x")
        ProcedureSecondary.objects.create(parent=outra_oci, child=usual, mandatory=False)

        migracao.aplicar(apps, None)

        link = ProcedureSecondary.objects.get(parent=principal, child__code=TELE)
        self.assertEqual(link.child_id, usual.pk)
        self.assertNotEqual(link.child_id, outra.pk)

    def test_sem_teleconsulta_no_catalogo_nao_a_inventa(self):
        principal, _ = cadastro_como_estava_em_producao(com_teleconsulta=False)
        migracao.aplicar(apps, None)

        self.assertFalse(ProcedureModel.objects.filter(code=TELE).exists())
        self.assertEqual(ProcedureSecondary.objects.filter(parent=principal).count(), 3)

    def test_banco_sem_a_oci_nao_faz_nada(self):
        migracao.aplicar(apps, None)
        migracao.reverter(apps, None)

        self.assertFalse(ProcedureModel.objects.exists())
        self.assertFalse(ProcedureRequirementGroup.objects.exists())
