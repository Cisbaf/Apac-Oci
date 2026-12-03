# T-051 — OCI 0904010031 alinhada ao SIGTAP 202610 e ao APAC Magnético 04.03

- **Fase:** 0
- **Status:** done
- **Depende de:** T-040, T-043
- **Branch:** `refactor/T-051-oci-0904010031-alinhada-ao-sigtap`

## Objetivo
A OCI `0904010031` deixar de exigir 3 itens marcados onde o programa aceita 2, e
passar a oferecer a teleconsulta — antes de Magé começar a usá-la neste sistema.

## Contexto / porquê
A plataforma nova (`apac-platform`, P-364, PR #23, em produção em 03/12/2026)
achou o erro testando a OCI no APAC Magnético 04.03; o legado em produção tinha
o **mesmo** cadastro (conferido em 03/12 no servidor físico, só leitura):
endoscopias `mandatory=True`, sem teleconsulta, sem grupo. Resultado: as duas
endoscopias nasciam obrigatórias e a PMAE (T-043) ainda pedia a consulta — o
usuário só avançava com 3 itens; o programa aceita uma endoscopia + a consulta.

**Causa:** em 202609a o `S_PAPA` trazia as duas endoscopias como `PAPA_TRAT=95`
(obrigatório); em 202610a viraram `01` e surgiu o atributo `072`, só nesta OCI.

## Escopo (o que fazer)
- Migration `0033` (idempotente, reversível, sem criar procedimento):
  1. endoscopias `0209040025`/`0209040041` passam a opcionais;
  2. grupo "ao menos 1 de" (`attribute_code="072"`) com as duas — necessário
     porque, com o passo 3, "consulta + teleconsulta" passaria na PMAE sem
     endoscopia e o programa recusa;
  3. teleconsulta `0301010307` como secundário opcional, teto 2.
- **`code` não é único neste banco:** a teleconsulta existe em dois registros
  (produção: id 243, usada em 20 OCIs; id 269, usada em 2). A migration usa a
  mais usada como secundária (desempate: menor id), nunca sorteia.
- Testes: migration (9, inclusive o código duplicado) e veredito do formulário
  sobre o cadastro novo (jest, 10 cenários).

## Fora de escopo
- As outras 7 OCIs que têm a consulta e não a teleconsulta no `S_PAPA`
  (`0904010015`, `0905010019/35/43/51`, `0908010044`) — cada uma pede teste
  próprio no programa.
- Tornar o grupo cobrado também na API (hoje só o formulário cobra os grupos,
  como nas demais OCIs — T-040).
- Mexer em `sigtap_auditar`: ele apaga par que a fonte não lista, **inclusive a
  teleconsulta**. É rodado à mão; **não rode `--aplicar` nesta OCI** sem antes
  tratar a exceção (a plataforma nova já tem — P-364).

## Arquivos
- `backend/src/procedure/migrations/0033_oci_0904010031_alinhada_ao_sigtap_202610.py`
- `backend/src/procedure/test_migration_0033.py`
- `frontend/src/app/solicitar/apacRequest/__tests__/validateSubProcedures.oci0904010031.test.ts`

## Critério de aceite
- [x] Uma endoscopia + consulta (ou teleconsulta) deixa seguir; consulta
      sozinha, endoscopia sozinha e "consulta + teleconsulta" não.
- [x] Migration aplicada sobre o `dumpdata procedure` real do servidor (966
      objetos): +1 par (teleconsulta id 243), +1 grupo, 345 pares intactos;
      reverter volta ao estado exato.
- [x] Arquivo exportado inalterado (golden file).

## Verificação
- Comportamento antes = depois? **Não, de propósito**: muda o cadastro da OCI
  (composição), não o conteúdo do export. APACs já aprovadas não mudam — o
  export lê os registros da APAC, não o cadastro.
- Gates: `bash scripts/verify.sh`.
- **Não verificado:** o APAC Magnético não foi reexecutado (os vereditos do
  programa vêm do teste feito na plataforma nova); "consulta + teleconsulta
  juntas" não foi testado no programa; o nome do atributo 072 não consta de
  nenhuma tabela local — conferir no SIGTAP.

## Deploy
`git pull` + `./start-prod.sh` no servidor físico (`/home/cisbaf/servers/Apac-Oci`):
o `entrypoint.sh` roda `migrate --noinput` na subida, então a migration entra
sozinha. Antes: conferir que a OCI ainda está como acima (endoscopias
obrigatórias, sem teleconsulta). Backup do MySQL antes do deploy, como nos
anteriores (`/home/cisbaf/backups`).
