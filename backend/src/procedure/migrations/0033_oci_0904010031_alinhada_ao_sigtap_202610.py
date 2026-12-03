# T-051: OCI 0904010031 (nasofaringe e orofaringe) alinhada ao SIGTAP 202610 e
# ao que o APAC Magnético 04.03 aceita.
#
# O cadastro foi feito quando o S_PAPA trazia as duas endoscopias como
# `PAPA_TRAT=95` (obrigatório). Na 202610a elas viraram `01` (compatível) e
# surgiu o atributo 072, só nesta OCI — a regra saiu do par e passou a ser "ao
# menos uma das duas". Resultado na tela: as duas endoscopias nasciam
# obrigatórias e a PMAE ainda pedia a consulta, então o usuário só avançava
# marcando 3 itens, quando o programa aceita 2 (uma endoscopia + a consulta).
#
# Três ajustes, que dependem uns dos outros:
#
# 1. As endoscopias passam a opcionais (`mandatory=False`) — é alinhar o
#    cadastro à tabela.
# 2. Grupo "ao menos 1 de" com as duas (mecanismo da T-040). Sem ele, com o
#    ajuste 3, "consulta + teleconsulta" passaria na PMAE (2 secundários, um
#    deles consulta) sem endoscopia nenhuma, e o programa recusa.
#    `attribute_code="072"` é rastreabilidade e é uma HIPÓTESE: 072 é o único
#    atributo novo nesta OCI justamente onde a regra mudou, mas o nome dele não
#    consta de nenhuma tabela que temos — conferir no SIGTAP.
# 3. Teleconsulta (0301010307) como secundário opcional, teto 2 (igual ao da
#    consulta). A regra PMAE já aceita os dois códigos; só faltava oferecê-la.
#    O S_PAPA não lista esse par: um `sigtap_auditar --aplicar` o apagaria.
#
# Banco sem a OCI sai sem fazer nada. Não cria procedimento: sem a teleconsulta
# no catálogo, o passo 3 é pulado.
#
# `code` NÃO é único neste banco: a teleconsulta existe em dois registros (em
# produção, id 243 "EM ATENÇÃO", usada em 20 OCIs, e id 269 "NA ATENÇÃO", usada
# em 2). Escolhe-se a mais usada como secundária (desempate: menor id), que é a
# que as outras OCIs já oferecem.
#
# O `reverse` volta ao estado anterior: endoscopias obrigatórias, grupo removido,
# par da teleconsulta removido (ele não existia; conferido em produção).
from django.db import migrations
from django.db.models import Count

PRINCIPAL = "0904010031"
ENDOSCOPIAS = ("0209040025", "0209040041")  # laringoscopia, videolaringoscopia
TELECONSULTA = "0301010307"
TETO_DA_TELECONSULTA = 2  # o mesmo da consulta nesta OCI

GRUPO_ATRIBUTO = "072"
GRUPO_DESCRICAO = (
    "Laringoscopia ou videolaringoscopia (o APAC Magnético exige ao menos uma "
    "das duas endoscopias)"
)


def _teleconsulta(ProcedureModel):
    return (
        ProcedureModel.objects.filter(code=TELECONSULTA, is_active=True)
        .annotate(usos=Count("parent_links"))
        .order_by("-usos", "id")
        .first()
    )


def aplicar(apps, schema_editor):
    ProcedureModel = apps.get_model("procedure", "ProcedureModel")
    ProcedureSecondary = apps.get_model("procedure", "ProcedureSecondary")
    ProcedureRequirementGroup = apps.get_model("procedure", "ProcedureRequirementGroup")

    principal = ProcedureModel.objects.filter(code=PRINCIPAL).first()
    if principal is None:
        return

    ProcedureSecondary.objects.filter(
        parent=principal, child__code__in=ENDOSCOPIAS
    ).update(mandatory=False)

    endoscopias = list(
        ProcedureSecondary.objects.filter(parent=principal, child__code__in=ENDOSCOPIAS)
        .select_related("child")
    )
    if endoscopias:
        grupo, _ = ProcedureRequirementGroup.objects.get_or_create(
            principal=principal,
            attribute_code=GRUPO_ATRIBUTO,
            defaults={"description": GRUPO_DESCRICAO, "minimum": 1},
        )
        grupo.members.set([link.child for link in endoscopias])

    tele = _teleconsulta(ProcedureModel)
    if tele is not None and not ProcedureSecondary.objects.filter(
        parent=principal, child__code=TELECONSULTA
    ).exists():
        ProcedureSecondary.objects.create(
            parent=principal, child=tele,
            mandatory=False, max_quantity=TETO_DA_TELECONSULTA,
        )


def reverter(apps, schema_editor):
    ProcedureModel = apps.get_model("procedure", "ProcedureModel")
    ProcedureSecondary = apps.get_model("procedure", "ProcedureSecondary")
    ProcedureRequirementGroup = apps.get_model("procedure", "ProcedureRequirementGroup")

    principal = ProcedureModel.objects.filter(code=PRINCIPAL).first()
    if principal is None:
        return

    ProcedureSecondary.objects.filter(parent=principal, child__code=TELECONSULTA).delete()
    ProcedureRequirementGroup.objects.filter(
        principal=principal, attribute_code=GRUPO_ATRIBUTO
    ).delete()
    ProcedureSecondary.objects.filter(
        parent=principal, child__code__in=ENDOSCOPIAS
    ).update(mandatory=True)


class Migration(migrations.Migration):

    dependencies = [
        ("procedure", "0032_marcar_pmae_e_remover_grupos_oci"),
    ]

    operations = [
        migrations.RunPython(aplicar, reverter),
    ]
