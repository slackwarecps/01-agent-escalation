# Plano Visual — Exercise 1: Multi-Tool Agent with Escalation Logic

## Context

O SDD está 100% alinhado com o Exercise 1 do PDF. Este plano traduz o SDD em um mapa visual de implementação por camada, com ordem de execução, dependências, e critérios de verificação.

---

## Arquitetura em Camadas

```
┌─────────────────────────────────────────────────────────────┐
│                        main.py (CLI)                        │
│           python src/main.py "user message here"            │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  agent/loop.py (Agentic Loop)               │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  while True:                                         │   │
│  │    response = client.messages.create(...)            │   │
│  │    if stop_reason == "end_turn"  → return text       │   │
│  │    if stop_reason == "tool_use"  → execute tools     │   │
│  │    else                          → handle unexpected │   │
│  └──────────────────────────────────────────────────────┘   │
└────────────────────────┬────────────────────────────────────┘
                         │ execute_tool(name, input)
                         ▼
┌─────────────────────────────────────────────────────────────┐
│             hooks/business_rules.py (Interceptor)           │
│                                                             │
│  pre_tool_hook(name, input)                                 │
│       │                                                     │
│  amount > $500?  ──YES──► return escalation payload         │
│       │                   (ESC-XXXXXXXX reference)          │
│       NO                                                    │
│       │                                                     │
│       ▼                                                     │
│  proceed to tool dispatch                                   │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│               tools/registry.py (Dispatcher)                │
│                                                             │
│  TOOL_SCHEMAS ──────────────────────► Claude API            │
│  TOOL_REGISTRY[name](input) ────────► execute function      │
└──────────┬────────────────────────────────────┬─────────────┘
           │                                    │
           ▼                                    ▼
┌─────────────────────┐             ┌─────────────────────────┐
│  tools/account.py   │             │  tools/transactions.py  │
│                     │             │                         │
│ get_account_balance │             │ process_transfer        │
│ get_account_stmt    │             │ request_refund          │
└─────────────────────┘             └─────────────────────────┘
           │                                    │
           └──────────────┬─────────────────────┘
                          │ error cases
                          ▼
┌─────────────────────────────────────────────────────────────┐
│             agent/error_handler.py (Error Factory)          │
│                                                             │
│  errorCategory  │ isRetryable │ Agent Behavior              │
│  ─────────────────────────────────────────────────────────  │
│  transient      │ true        │ retry up to 2x              │
│  validation     │ false       │ explain input problem       │
│  permission     │ false       │ explain policy              │
│  business       │ false       │ explain rule, offer help    │
└─────────────────────────────────────────────────────────────┘
```

---

## Fluxo de Dados: Multi-Concern Request

```
User: "Check balance, show transactions, refund TXN-9921 $75"
                         │
                         ▼
              ┌─────────────────┐
              │  Claude decides │  stop_reason = "tool_use"
              │  3 tool calls   │
              └────────┬────────┘
          ┌────────────┼────────────┐
          ▼            ▼            ▼
  get_account_   get_account_  request_refund
  balance        statement     TXN-9921 $75
          │            │            │
          └────────────┼────────────┘
                       ▼
              tool_results → messages
                       │
                       ▼
              ┌─────────────────┐
              │  Claude sintetiza│  stop_reason = "end_turn"
              │  1 resposta só  │
              └─────────────────┘
                       │
                       ▼
       "Your balance is $3200. Recent transactions: ..."
```

---

## Fluxo de Dados: Escalation Hook

```
User: "Transfer $1,200 to ACC-002"
                         │
                         ▼
           stop_reason = "tool_use"
           tool: process_transfer
           input: {amount: 1200.00}
                         │
                         ▼
              pre_tool_hook() fires
                         │
              1200 > 500? YES
                         │
                         ▼
           return escalation payload
           {
             isError: true,
             errorCategory: "business",
             escalated: true,
             description: "ESC-A3F7B2C1 ..."
           }
                         │
           Tool NEVER executes ◄──── Key invariant
                         │
                         ▼
           Claude receives error result
           stop_reason = "end_turn"
                         │
                         ▼
        "Your transfer of $1,200 has been escalated
         to a human specialist. Reference: ESC-A3F7B2C1.
         You will be contacted within 2 business hours."
```

---

## Ordem de Implementação

```
Fase 1: Fundação (sem dependências)
────────────────────────────────────
[1] requirements.txt           (anthropic, python-dotenv, pytest)
[2] src/__init__.py            (pacote Python)
[3] src/tools/__init__.py
[4] src/agent/__init__.py
[5] src/hooks/__init__.py

Fase 2: Dados e Erros
──────────────────────────────────────────
[6] src/agent/error_handler.py (make_error factory, error constants)
[7] src/tools/account.py       (get_account_balance, get_account_statement)
[8] src/tools/transactions.py  (process_transfer, request_refund)

Fase 3: Orquestração
──────────────────────────────────────────
[9]  src/tools/registry.py      (TOOL_SCHEMAS + TOOL_REGISTRY dispatcher)
[10] src/hooks/business_rules.py (pre_tool_hook interceptor)
[11] src/agent/loop.py          (run_agent com stop_reason controller)
[12] src/main.py                (CLI entry point)

Fase 4: Testes
──────────────────────────────────────────
[13] tests/__init__.py
[14] tests/test_tools.py        (unit tests para account + transactions)
[15] tests/test_loop.py         (stop_reason handling, multi-concern)
[16] tests/test_escalation.py   (hook + escalation threshold)

Fase 5: Documentação
──────────────────────────────────────────
[17] README.md                  (setup + exercise mapping)
```

---

## Critérios de Verificação (5 cenários)

```
Cenário 1 — Balance query básico
  Input : "What is the balance of account ACC-001?"
  Expect: 1 tool call → get_account_balance → end_turn
  Verify: resposta menciona $3200.00

Cenário 2 — Multi-concern (3 tool calls)
  Input : "Check balance, show transactions, refund TXN-9921 $75"
  Expect: 3 tool calls em 1 turno → síntese única
  Verify: 1 resposta cobre os 3 tópicos

Cenário 3 — Escalation hook (hook intercepta, tool NÃO executa)
  Input : "Transfer $1,200 from ACC-001 to ACC-002"
  Expect: pre_tool_hook retorna payload, ESC-XXXXXXXX na resposta
  Verify: nenhuma transferência ocorreu nos ACCOUNTS mock

Cenário 4 — Transient error (retry automático)
  Input : "Check balance for ACC-TIMEOUT"
  Expect: tool retorna transient error → loop retenta 1x → explica falha
  Verify: log mostra 2 tentativas

Cenário 5 — Validation error (sem retry)
  Input : "Check balance for ACC-INVALID"
  Expect: tool retorna validation error → Claude explica sem retry
  Verify: log mostra 1 tentativa apenas
```

---

## Arquivos Críticos (mapeamento Exercise → Código)

| Exercise Step | Arquivo | Função-chave |
|---|---|---|
| Step 1 — Tool descriptions | `tools/registry.py` | `TOOL_SCHEMAS` list |
| Step 2 — Agentic loop | `agent/loop.py` | `run_agent()` |
| Step 3 — Structured errors | `agent/error_handler.py` | `make_error()` |
| Step 4 — Programmatic hook | `hooks/business_rules.py` | `pre_tool_hook()` |
| Step 5 — Multi-concern test | `tests/test_loop.py` | `test_multi_concern()` |
