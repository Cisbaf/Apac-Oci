import { validateSubProcedures } from "../components/forms/validates/validateSubProcedures";
import { SubProceduresForm } from "../schemas/requestForm";
import Procedure, { RequirementGroup } from "@/shared/schemas/procedure";

/**
 * T-051 — OCI 0904010031 depois da migration 0033: o cadastro passa a ser o do
 * SIGTAP 202610 (endoscopias opcionais, grupo "ao menos 1 de" com as duas,
 * teleconsulta oferecida). Antes dela o usuário só avançava marcando 3 itens;
 * o APAC Magnético 04.03 aceita 2. O que se prova aqui é o veredito do
 * formulário sobre o cadastro novo — passa o que o programa aceita, bloqueia o
 * que ele recusa.
 */

function procedimento(id: number, name: string, code: string): Procedure {
  return {
    id, name, code, pmae: false, mandatory: false, max_quantity: null,
    is_active: true, cid: [], requires_secondary_cid: false, secondary_cids: [],
    requirement_groups: [], children: [],
    created_at: "2026-12-01T00:00:00Z", updated_at: "2026-12-01T00:00:00Z",
  };
}

function marcar(procedure: Procedure, checked: boolean): SubProceduresForm {
  return { procedure, quantity: 1, checked };
}

const LARINGO = procedimento(1, "Laringoscopia", "0209040025");
const VIDEO = procedimento(2, "Videolaringoscopia", "0209040041");
const CONSULTA = procedimento(3, "Consulta médica", "0301010072");
const TELE = procedimento(4, "Teleconsulta médica", "0301010307");

const OCI: Procedure = {
  ...procedimento(99, "OCI nasofaringe e orofaringe", "0904010031"),
  pmae: true,
  children: [LARINGO, VIDEO, CONSULTA, TELE],
};

const GRUPO_ENDOSCOPIA: RequirementGroup = {
  id: 1,
  description: "Laringoscopia ou videolaringoscopia (o APAC Magnético exige ao menos uma das duas endoscopias)",
  minimum: 1,
  member_ids: [LARINGO.id, VIDEO.id],
};

function pacote(...marcados: Procedure[]) {
  return [LARINGO, VIDEO, CONSULTA, TELE].map(p => marcar(p, marcados.includes(p)));
}

const valida = (...marcados: Procedure[]) =>
  validateSubProcedures(pacote(...marcados), [GRUPO_ENDOSCOPIA], OCI);

describe("OCI 0904010031 depois da T-051", () => {
  it.each([
    ["uma endoscopia e a consulta", [LARINGO, CONSULTA]],
    ["a outra endoscopia e a consulta", [VIDEO, CONSULTA]],
    ["as duas endoscopias e a consulta", [LARINGO, VIDEO, CONSULTA]],
    ["uma endoscopia e a teleconsulta", [LARINGO, TELE]],
    ["a outra endoscopia e a teleconsulta", [VIDEO, TELE]],
  ])("deixa seguir com %s", (_nome, marcados) => {
    expect(valida(...marcados).success).toBe(true);
  });

  it.each([
    ["só a consulta", [CONSULTA]],
    ["só uma endoscopia", [LARINGO]],
    ["as duas endoscopias, sem consulta", [LARINGO, VIDEO]],
    // O caso que justifica o grupo: sem ele a PMAE ficaria satisfeita
    // (2 secundários, um deles consulta) e o programa recusaria.
    ["consulta e teleconsulta, sem endoscopia", [CONSULTA, TELE]],
    ["só a teleconsulta", [TELE]],
  ])("bloqueia com %s", (_nome, marcados) => {
    expect(valida(...marcados).success).toBe(false);
  });
});
