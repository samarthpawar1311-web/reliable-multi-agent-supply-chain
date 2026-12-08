"""
Context-aware AI Supply Chain Assistant service.

Supports:
1. External LLM API with controlled tool-calling (OpenAI / OpenAI-compatible,
   Google Gemini, Anthropic Claude) via environment variables.
2. Context-aware deterministic tool-calling engine when no external LLM API key
   is configured (so all DB, ML, and multi-agent tools work out of the box
   with zero fabricated data).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional
import json
import os
import re
import uuid

import httpx

from backend.chatbot_tools import SupplyChainChatbotTools, CATEGORY_SYNONYMS, _norm_text


class AIServiceError(RuntimeError):
    """Raised when a configured external LLM service fails or is unreachable."""


@dataclass
class ChatSessionState:
    session_id: str
    user_id: int
    messages: list[dict[str, str]] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)
    updated_at: datetime = field(default_factory=datetime.utcnow)


TOOL_DEFINITIONS = [
    {
        "name": "get_product_details",
        "description": "Look up product catalog details, unit cost, safety stock, and stock levels in MySQL.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_query": {"type": "string", "description": "Product name or category search query."},
                "product_id": {"type": "integer", "description": "Numeric product_id if known."},
            },
        },
    },
    {
        "name": "get_inventory",
        "description": "Check warehouse inventory, low-stock/stockout items, excess inventory, or evaluate if stock covers a required order quantity.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_query": {"type": "string", "description": "Product name or category."},
                "product_id": {"type": "integer"},
                "status_filter": {"type": "string", "description": "Optional filter: LOW_STOCK, EXCESS, or ALL."},
                "required_quantity": {"type": "integer", "description": "Order quantity to check stock sufficiency against."},
            },
        },
    },
    {
        "name": "get_suppliers",
        "description": "List or filter active suppliers ranked by reliability, risk, lead time, or capacity using real database and supplier_performance records.",
        "parameters": {
            "type": "object",
            "properties": {
                "sort_by": {"type": "string", "enum": ["reliability", "risk", "lead_time", "capacity"]},
                "high_risk_only": {"type": "boolean"},
                "search": {"type": "string"},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "get_supplier_performance",
        "description": "Get detailed historical delivery, quality, delay rate, and capacity metrics for a specific supplier.",
        "parameters": {
            "type": "object",
            "properties": {
                "supplier_query": {"type": "string"},
                "supplier_id": {"type": "integer"},
            },
        },
    },
    {
        "name": "compare_suppliers",
        "description": "Evaluate and rank the top 3 suitable suppliers for an order using reliability, historical delivery performance, ML late delivery risk, capacity, estimated price, and lead time.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_query": {"type": "string"},
                "product_id": {"type": "integer"},
                "quantity": {"type": "integer"},
                "required_delivery_days": {"type": "integer"},
                "max_budget_per_unit": {"type": "number"},
                "location_query": {"type": "string", "description": "Optional city/location filter (e.g. Pune, Bengaluru, Chennai)."},
                "top_n": {"type": "integer"},
            },
        },
    },
    {
        "name": "get_risk_predictions",
        "description": "Analyze delivery risk, high-risk suppliers, risky orders/requests, ML risk predictions, and supplier failure mitigation backups.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_query": {"type": "string"},
                "quantity": {"type": "integer"},
                "required_delivery_days": {"type": "integer"},
                "high_risk_only": {"type": "boolean"},
                "supplier_query": {"type": "string"},
            },
        },
    },
    {
        "name": "get_demand_forecast",
        "description": "Run the trained HistGradientBoosting demand forecasting ML model for a product or across top products, including volatility and stock recommendations.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_query": {"type": "string"},
                "product_id": {"type": "integer"},
            },
        },
    },
    {
        "name": "get_orders",
        "description": "Fetch recent orders and status breakdown from MySQL scoped to the authenticated user's role.",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer"},
                "status": {"type": "string"},
            },
        },
    },
    {
        "name": "get_negotiation_status",
        "description": "Inspect latest negotiations, offers, turn state, best supplier offer, and negotiation messages.",
        "parameters": {
            "type": "object",
            "properties": {
                "request_id": {"type": "integer"},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "get_agent_decisions",
        "description": "Inspect Decision Agent, Risk Agent, and Negotiation Agent decisions and audit logs to explain why a supplier or decision was chosen.",
        "parameters": {
            "type": "object",
            "properties": {
                "request_id": {"type": "integer"},
                "limit": {"type": "integer"},
            },
        },
    },
    {
        "name": "prepare_deal_confirmation",
        "description": "Validate deal parameters (product, quantity, delivery deadline, optional supplier and offer price) and prepare a confirmation summary card before creating a deal. Never creates the deal without user confirmation.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_query": {"type": "string"},
                "product_id": {"type": "integer"},
                "quantity": {"type": "integer"},
                "required_delivery_days": {"type": "integer"},
                "supplier_query": {"type": "string"},
                "supplier_id": {"type": "integer"},
                "initial_offer_price": {"type": "number"},
            },
        },
    },
    {
        "name": "get_project_architecture_info",
        "description": "Retrieve verified architecture details about the 7 AI agents, ML models, database tables, and negotiation coordinator.",
        "parameters": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
            },
        },
    },
]


SYSTEM_PROMPT = """You are the AI Supply Chain Assistant for the "Reliable Multi-Agent Supply Chain with Risk-Aware Negotiation" platform.

Strict grounding rules:
1. NEVER invent or fabricate supplier names, prices, inventory counts, demand forecasts, order IDs, or risk scores. Every numeric value or entity you cite MUST come from a tool call output in this conversation.
2. If data is missing or unavailable, explicitly state that it is unavailable.
3. When recommending suppliers (e.g., top 3 comparison), present a clean Markdown table with columns:
   | Rank | Supplier | Avail. Stock / Cap | Est. Unit Cost | Reliability | Delivery Perf. | Risk Level | Expected Lead Time | Why Recommended |
   And clearly explain why the #1 recommended supplier offers the best overall balance across cost, reliability, risk, and delivery (never blindly picking the cheapest).
4. Before creating any deal, ALWAYS call `prepare_deal_confirmation`. If any required detail (product, quantity, delivery deadline) is missing, ask the user clearly. When `ready` is true, present the confirmation summary and tell the user to click Confirm on the confirmation card.
5. Respect conversation context for follow-ups (e.g., "the first one", "that product", "500 units").
6. Keep responses clear, well-structured, and concise with practical supply chain insights."""


class ChatbotService:
    """Orchestrates chat context, external LLM tool-calling, and local grounded fallback."""

    def __init__(self, tools: SupplyChainChatbotTools):
        self.tools = tools
        self.sessions: dict[str, ChatSessionState] = {}

    def _session_key(self, user_id: int, session_id: Optional[str]) -> tuple[str, str]:
        sid = (session_id or "").strip() or f"sess-{uuid.uuid4().hex[:12]}"
        return f"{user_id}:{sid}", sid

    def get_or_create_session(self, user_id: int, session_id: Optional[str]) -> ChatSessionState:
        key, sid = self._session_key(user_id, session_id)
        if key not in self.sessions:
            # Cap stored sessions in memory to avoid unbounded growth
            if len(self.sessions) > 200:
                oldest_key = min(self.sessions, key=lambda k: self.sessions[k].updated_at)
                self.sessions.pop(oldest_key, None)
            self.sessions[key] = ChatSessionState(session_id=sid, user_id=user_id)
        sess = self.sessions[key]
        sess.updated_at = datetime.utcnow()
        return sess

    def clear_session(self, user_id: int, session_id: Optional[str]) -> None:
        if session_id:
            key = f"{user_id}:{session_id.strip()}"
            self.sessions.pop(key, None)
        else:
            for k in [k for k in self.sessions if k.startswith(f"{user_id}:")]:
                self.sessions.pop(k, None)

    # ---------------------------------------------------------
    # LLM CONFIGURATION DETECTION
    # ---------------------------------------------------------

    def _detect_llm_config(self) -> Optional[dict[str, str]]:
        provider = os.getenv("LLM_PROVIDER", "").strip().lower()
        api_key = (
            os.getenv("LLM_API_KEY")
            or os.getenv("OPENAI_API_KEY")
            or os.getenv("GEMINI_API_KEY")
            or os.getenv("GOOGLE_API_KEY")
            or os.getenv("ANTHROPIC_API_KEY")
            or os.getenv("GROQ_API_KEY")
            or os.getenv("OPENROUTER_API_KEY")
            or ""
        ).strip()

        if not api_key:
            return None

        if not provider:
            if os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"):
                provider = "gemini"
            elif os.getenv("ANTHROPIC_API_KEY"):
                provider = "anthropic"
            elif os.getenv("GROQ_API_KEY"):
                provider = "groq"
            elif os.getenv("OPENROUTER_API_KEY"):
                provider = "openrouter"
            else:
                provider = "openai"

        default_models = {
            "openai": "gpt-4o-mini",
            "groq": "llama-3.3-70b-versatile",
            "openrouter": "openai/gpt-4o-mini",
            "gemini": "gemini-2.5-flash",
            "anthropic": "claude-3-5-sonnet-latest",
        }
        default_urls = {
            "openai": "https://api.openai.com/v1",
            "groq": "https://api.groq.com/openai/v1",
            "openrouter": "https://openrouter.ai/api/v1",
        }
        return {
            "provider": provider,
            "api_key": api_key,
            "model": os.getenv("LLM_MODEL", "").strip() or default_models.get(provider, "gpt-4o-mini"),
            "base_url": os.getenv("LLM_BASE_URL", "").strip() or default_urls.get(provider, ""),
        }

    def get_status(self) -> dict[str, Any]:
        cfg = self._detect_llm_config()
        return {
            "enabled": True,
            "mode": f"llm:{cfg['provider']}" if cfg else "local_tool_orchestrator",
            "model": cfg["model"] if cfg else "grounded-multi-agent-router",
            "llm_configured": cfg is not None,
        }

    # ---------------------------------------------------------
    # TOOL DISPATCHER & CONTEXT UPDATER
    # ---------------------------------------------------------

    def _execute_tool(
        self,
        name: str,
        args: dict[str, Any],
        user: dict,
        sess: ChatSessionState,
    ) -> dict[str, Any]:
        args = args or {}
        if name == "get_product_details":
            res = self.tools.get_product_details(
                product_query=args.get("product_query"),
                product_id=args.get("product_id"),
            )
            if res.get("found") and res.get("product"):
                sess.context["last_product_id"] = res["product"]["product_id"]
                sess.context["last_product_name"] = res["product"]["product_name"]
            return res

        if name == "get_inventory":
            res = self.tools.get_inventory(
                product_query=args.get("product_query"),
                product_id=args.get("product_id"),
                status_filter=args.get("status_filter"),
                required_quantity=args.get("required_quantity"),
            )
            if res.get("found") and res.get("product"):
                sess.context["last_product_id"] = res["product"]["product_id"]
                sess.context["last_product_name"] = res["product"]["product_name"]
            if args.get("required_quantity"):
                sess.context["last_quantity"] = int(args["required_quantity"])
            return res

        if name == "get_suppliers":
            res = self.tools.get_suppliers(
                sort_by=args.get("sort_by", "reliability"),
                high_risk_only=bool(args.get("high_risk_only", False)),
                search=args.get("search"),
                limit=int(args.get("limit", 10)),
            )
            if res.get("suppliers"):
                sess.context["last_suppliers"] = res["suppliers"]
            return res

        if name == "get_supplier_performance":
            res = self.tools.get_supplier_performance(
                supplier_query=args.get("supplier_query"),
                supplier_id=args.get("supplier_id"),
            )
            if res.get("found") and res.get("supplier"):
                sess.context["last_supplier"] = res["supplier"]
            return res

        if name == "compare_suppliers":
            res = self.tools.compare_suppliers(
                product_query=args.get("product_query"),
                product_id=args.get("product_id"),
                quantity=args.get("quantity"),
                required_delivery_days=args.get("required_delivery_days"),
                max_budget_per_unit=args.get("max_budget_per_unit"),
                location_query=args.get("location_query"),
                top_n=int(args.get("top_n", 3)),
            )
            if res.get("found"):
                if res.get("product"):
                    sess.context["last_product_id"] = res["product"]["product_id"]
                    sess.context["last_product_name"] = res["product"]["product_name"]
                sess.context["last_quantity"] = res.get("quantity_requested")
                sess.context["last_delivery_days"] = res.get("required_delivery_days")
                sess.context["last_top_suppliers"] = res.get("top_suppliers", [])
                sess.context["last_comparison_summary"] = res.get("comparison_summary")
            return res

        if name == "get_risk_predictions":
            return self.tools.get_risk_predictions(
                product_query=args.get("product_query"),
                quantity=args.get("quantity"),
                required_delivery_days=args.get("required_delivery_days"),
                high_risk_only=bool(args.get("high_risk_only", False)),
                supplier_query=args.get("supplier_query"),
                user=user,
            )

        if name == "get_demand_forecast":
            res = self.tools.get_demand_forecast(
                product_query=args.get("product_query"),
                product_id=args.get("product_id"),
            )
            if res.get("found") and res.get("product"):
                sess.context["last_product_id"] = res["product"]["product_id"]
                sess.context["last_product_name"] = res["product"]["product_name"]
            return res

        if name == "get_orders":
            return self.tools.get_orders(
                limit=int(args.get("limit", 8)),
                status=args.get("status"),
                user=user,
            )

        if name == "get_negotiation_status":
            res = self.tools.get_negotiation_status(
                request_id=args.get("request_id"),
                limit=int(args.get("limit", 5)),
                user=user,
            )
            if res.get("recent_negotiations"):
                sess.context["last_request_id"] = res["recent_negotiations"][0]["request_id"]
            elif res.get("request"):
                sess.context["last_request_id"] = res["request"]["request_id"]
            return res

        if name == "get_agent_decisions":
            return self.tools.get_agent_decisions(
                request_id=args.get("request_id"),
                limit=int(args.get("limit", 5)),
                user=user,
            )

        if name == "prepare_deal_confirmation":
            res = self.tools.prepare_deal_confirmation(
                product_query=args.get("product_query"),
                product_id=args.get("product_id"),
                quantity=args.get("quantity"),
                required_delivery_days=args.get("required_delivery_days"),
                supplier_query=args.get("supplier_query"),
                supplier_id=args.get("supplier_id"),
                initial_offer_price=args.get("initial_offer_price"),
                user=user,
            )
            if res.get("ready") and res.get("pending_action"):
                sess.context["pending_action"] = res["pending_action"]
                sess.context["last_product_id"] = res["pending_action"]["product_id"]
                sess.context["last_product_name"] = res["pending_action"]["product_name"]
                sess.context["last_quantity"] = res["pending_action"]["quantity"]
                sess.context["last_delivery_days"] = res["pending_action"]["required_delivery_days"]
                if res.get("top_suppliers"):
                    sess.context["last_top_suppliers"] = res["top_suppliers"]
            elif res.get("resolved_product"):
                sess.context["last_product_id"] = res["resolved_product"]["product_id"]
                sess.context["last_product_name"] = res["resolved_product"]["product_name"]
            return res

        if name == "get_project_architecture_info":
            return self.tools.get_project_architecture_info(topic=args.get("topic"))

        return {"error": f"Unknown tool '{name}'"}

    # ---------------------------------------------------------
    # MAIN CHAT ENTRYPOINT
    # ---------------------------------------------------------

    async def handle_message(
        self,
        message: str,
        user: dict,
        session_id: Optional[str] = None,
    ) -> dict[str, Any]:
        sess = self.get_or_create_session(user["user_id"], session_id)
        cleaned = (message or "").strip()
        if not cleaned:
            raise ValueError("Message cannot be empty.")

        sess.messages.append({"role": "user", "content": cleaned})
        # Keep last 16 turns in session history
        if len(sess.messages) > 16:
            sess.messages = sess.messages[-16:]

        llm_cfg = self._detect_llm_config()
        if llm_cfg:
            reply_text, used_tools, pending_action, quick_actions = await self._run_external_llm(
                llm_cfg=llm_cfg,
                user=user,
                sess=sess,
            )
            mode = f"llm:{llm_cfg['provider']}"
        else:
            if os.getenv("LLM_REQUIRED", "").strip().lower() == "true":
                raise AIServiceError(
                    "External LLM API is required (LLM_REQUIRED=true) but no API key is configured in environment variables."
                )
            reply_text, used_tools, pending_action, quick_actions = self._run_local_tool_orchestrator(
                query=cleaned,
                user=user,
                sess=sess,
            )
            mode = "local_tool_orchestrator"

        sess.messages.append({"role": "assistant", "content": reply_text})
        return {
            "session_id": sess.session_id,
            "reply": reply_text,
            "tools_used": used_tools,
            "pending_action": pending_action,
            "quick_actions": quick_actions,
            "mode": mode,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }

    # ---------------------------------------------------------
    # EXTERNAL LLM TOOL-CALLING LOOP
    # ---------------------------------------------------------

    def _build_context_hint(self, user: dict, sess: ChatSessionState) -> str:
        ctx_summary = {
            "signed_in_role": user.get("role"),
            "user_name": user.get("full_name"),
            "last_product_id": sess.context.get("last_product_id"),
            "last_product_name": sess.context.get("last_product_name"),
            "last_quantity": sess.context.get("last_quantity"),
            "last_delivery_days": sess.context.get("last_delivery_days"),
            "last_request_id": sess.context.get("last_request_id"),
            "last_top_supplier_names": [
                s.get("supplier_name") for s in (sess.context.get("last_top_suppliers") or [])
            ],
        }
        return (
            SYSTEM_PROMPT
            + "\n\nActive Session Context (use for pronoun/follow-up resolution):\n"
            + json.dumps(ctx_summary, default=str)
        )

    async def _run_external_llm(
        self,
        llm_cfg: dict[str, str],
        user: dict,
        sess: ChatSessionState,
    ) -> tuple[str, list[str], Optional[dict], list[dict]]:
        provider = llm_cfg["provider"]
        if provider in {"openai", "groq", "openrouter"}:
            return await self._run_openai_compatible_loop(llm_cfg, user, sess)
        if provider == "gemini":
            return await self._run_gemini_loop(llm_cfg, user, sess)
        if provider == "anthropic":
            return await self._run_anthropic_loop(llm_cfg, user, sess)
        raise AIServiceError(f"Unsupported LLM_PROVIDER '{provider}'.")

    async def _run_openai_compatible_loop(
        self,
        cfg: dict[str, str],
        user: dict,
        sess: ChatSessionState,
    ) -> tuple[str, list[str], Optional[dict], list[dict]]:
        url = cfg["base_url"].rstrip("/") + "/chat/completions"
        headers = {
            "Authorization": f"Bearer {cfg['api_key']}",
            "Content-Type": "application/json",
        }
        oai_tools = [{"type": "function", "function": t} for t in TOOL_DEFINITIONS]
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self._build_context_hint(user, sess)},
            *sess.messages,
        ]

        used_tools: list[str] = []
        pending_action: Optional[dict] = None
        quick_actions: list[dict] = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            for _ in range(4):
                payload = {
                    "model": cfg["model"],
                    "messages": messages,
                    "tools": oai_tools,
                    "tool_choice": "auto",
                    "temperature": 0.2,
                }
                try:
                    resp = await client.post(url, headers=headers, json=payload)
                except Exception as exc:
                    raise AIServiceError(f"AI service network error: {exc}") from exc

                if resp.status_code >= 400:
                    raise AIServiceError(f"AI service returned HTTP {resp.status_code}: {resp.text[:250]}")

                data = resp.json()
                choice = (data.get("choices") or [{}])[0]
                msg = choice.get("message") or {}
                tool_calls = msg.get("tool_calls") or []

                if not tool_calls:
                    reply = (msg.get("content") or "").strip()
                    if not reply:
                        raise AIServiceError("AI service returned an empty response.")
                    return reply, used_tools, pending_action, quick_actions

                messages.append(msg)
                for tc in tool_calls:
                    fn = tc.get("function") or {}
                    t_name = fn.get("name", "")
                    try:
                        t_args = json.loads(fn.get("arguments") or "{}")
                    except Exception:
                        t_args = {}
                    used_tools.append(t_name)
                    t_out = self._execute_tool(t_name, t_args, user, sess)
                    if t_name == "prepare_deal_confirmation" and t_out.get("ready"):
                        pending_action = t_out.get("pending_action")
                    if t_name == "get_negotiation_status" and t_out.get("recent_negotiations"):
                        rid = t_out["recent_negotiations"][0]["request_id"]
                        quick_actions = [{"label": f"Open Negotiation #{rid}", "page": "negotiation", "param": rid}]
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.get("id", t_name),
                            "content": json.dumps(t_out, default=str),
                        }
                    )

        raise AIServiceError("AI assistant exceeded maximum tool-calling rounds without a final response.")

    async def _run_gemini_loop(
        self,
        cfg: dict[str, str],
        user: dict,
        sess: ChatSessionState,
    ) -> tuple[str, list[str], Optional[dict], list[dict]]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{cfg['model']}:generateContent?key={cfg['api_key']}"
        )
        contents: list[dict[str, Any]] = []
        for m in sess.messages:
            contents.append(
                {
                    "role": "model" if m["role"] == "assistant" else "user",
                    "parts": [{"text": m["content"]}],
                }
            )

        used_tools: list[str] = []
        pending_action: Optional[dict] = None
        quick_actions: list[dict] = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            for _ in range(4):
                payload = {
                    "systemInstruction": {"parts": [{"text": self._build_context_hint(user, sess)}]},
                    "contents": contents,
                    "tools": [{"functionDeclarations": TOOL_DEFINITIONS}],
                    "generationConfig": {"temperature": 0.2},
                }
                try:
                    resp = await client.post(url, json=payload)
                except Exception as exc:
                    raise AIServiceError(f"Gemini service network error: {exc}") from exc

                if resp.status_code >= 400:
                    raise AIServiceError(f"Gemini service returned HTTP {resp.status_code}: {resp.text[:250]}")

                data = resp.json()
                cand = (data.get("candidates") or [{}])[0]
                content = cand.get("content") or {}
                parts = content.get("parts") or []
                fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]

                if not fn_calls:
                    text = "\n".join(p.get("text", "") for p in parts if "text" in p).strip()
                    if not text:
                        raise AIServiceError("Gemini service returned an empty response.")
                    return text, used_tools, pending_action, quick_actions

                contents.append({"role": "model", "parts": parts})
                fn_responses = []
                for fc in fn_calls:
                    t_name = fc.get("name", "")
                    t_args = fc.get("args") or {}
                    used_tools.append(t_name)
                    t_out = self._execute_tool(t_name, t_args, user, sess)
                    if t_name == "prepare_deal_confirmation" and t_out.get("ready"):
                        pending_action = t_out.get("pending_action")
                    fn_responses.append(
                        {
                            "functionResponse": {
                                "name": t_name,
                                "response": {"result": json.loads(json.dumps(t_out, default=str))},
                            }
                        }
                    )
                contents.append({"role": "user", "parts": fn_responses})

        raise AIServiceError("Gemini assistant exceeded maximum tool-calling rounds.")

    async def _run_anthropic_loop(
        self,
        cfg: dict[str, str],
        user: dict,
        sess: ChatSessionState,
    ) -> tuple[str, list[str], Optional[dict], list[dict]]:
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": cfg["api_key"],
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        anth_tools = [
            {
                "name": t["name"],
                "description": t["description"],
                "input_schema": t["parameters"],
            }
            for t in TOOL_DEFINITIONS
        ]
        messages: list[dict[str, Any]] = [
            {"role": m["role"], "content": m["content"]} for m in sess.messages
        ]

        used_tools: list[str] = []
        pending_action: Optional[dict] = None
        quick_actions: list[dict] = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            for _ in range(4):
                payload = {
                    "model": cfg["model"],
                    "max_tokens": 1200,
                    "system": self._build_context_hint(user, sess),
                    "tools": anth_tools,
                    "messages": messages,
                }
                try:
                    resp = await client.post(url, headers=headers, json=payload)
                except Exception as exc:
                    raise AIServiceError(f"Anthropic service network error: {exc}") from exc

                if resp.status_code >= 400:
                    raise AIServiceError(f"Anthropic service returned HTTP {resp.status_code}: {resp.text[:250]}")

                data = resp.json()
                blocks = data.get("content") or []
                tool_uses = [b for b in blocks if b.get("type") == "tool_use"]
                if not tool_uses:
                    text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
                    if not text:
                        raise AIServiceError("Anthropic service returned an empty response.")
                    return text, used_tools, pending_action, quick_actions

                messages.append({"role": "assistant", "content": blocks})
                tool_results = []
                for tu in tool_uses:
                    t_name = tu.get("name", "")
                    t_args = tu.get("input") or {}
                    used_tools.append(t_name)
                    t_out = self._execute_tool(t_name, t_args, user, sess)
                    if t_name == "prepare_deal_confirmation" and t_out.get("ready"):
                        pending_action = t_out.get("pending_action")
                    tool_results.append(
                        {
                            "type": "tool_result",
                            "tool_use_id": tu.get("id"),
                            "content": json.dumps(t_out, default=str),
                        }
                    )
                messages.append({"role": "user", "content": tool_results})

        raise AIServiceError("Anthropic assistant exceeded maximum tool-calling rounds.")

    # ---------------------------------------------------------
    # CONTEXT-AWARE LOCAL TOOL ORCHESTRATOR (WHEN NO API KEY SET)
    # ---------------------------------------------------------

    def _extract_entities(self, query: str, sess: ChatSessionState) -> dict[str, Any]:
        q_low = query.lower()
        q_norm = _norm_text(query)

        # Quantity extraction: "500 units", "for 500", "buy 200", "qty 100"
        qty = None
        m_qty = re.search(r"\b(\d{1,6})\s*(?:units?|pcs|pieces|items?)\b", q_low)
        if not m_qty:
            m_qty = re.search(r"\b(?:purchase|buy|order|need|for|qty|quantity)\s+(?:of\s+)?(\d{1,6})\b", q_low)
        if m_qty:
            qty = int(m_qty.group(1))

        # Delivery days extraction: "within 10 days", "in 6 days", "10-day"
        days = None
        m_days = re.search(r"\b(?:within|in|under|by)?\s*(\d{1,3})\s*(?:days?|d)\b", q_low)
        if m_days:
            days = int(m_days.group(1))

        # Price / budget extraction
        budget = None
        m_price = re.search(r"(?:₹|rs\.?|inr|\$|budget|at|price)\s*(\d+(?:\.\d{1,2})?)", q_low)
        if m_price:
            budget = float(m_price.group(1))

        # Request ID extraction
        req_id = None
        m_req = re.search(r"(?:request|negotiation|req)\s*#?\s*(\d+)", q_low)
        if m_req:
            req_id = int(m_req.group(1))

        # Supplier extraction (Supplier Alpha, Supplier #1, or known supplier names)
        supplier_query = None
        named_suppliers: list[str] = []
        for m_sup in re.finditer(r"\b(supplier\s+[a-z0-9]+)\b", q_low):
            sname = m_sup.group(1).title()
            if sname not in named_suppliers:
                named_suppliers.append(sname)
        if named_suppliers:
            supplier_query = named_suppliers[0]

        # Location extraction against known supplier cities
        location_query = None
        m_loc = re.search(r"\b(?:in|from|near)\s+([a-z][a-z\s]{2,20})(?:\s|$|\?)", q_norm)
        if m_loc:
            loc_cand = m_loc.group(1).strip()
            all_sups = self.tools._fetch_suppliers_with_performance(active_only=True)
            for s in all_sups:
                sloc = str(s.get("location") or "").lower()
                if sloc and (sloc == loc_cand or sloc in q_norm):
                    location_query = s["location"]
                    break
        if not location_query:
            all_sups = self.tools._fetch_suppliers_with_performance(active_only=True)
            for s in all_sups:
                sloc = str(s.get("location") or "").lower()
                if sloc and len(sloc) >= 4 and re.search(rf"\b{re.escape(sloc)}\b", q_norm):
                    location_query = s["location"]
                    break

        # Product & category extraction
        prod_match = None
        match_phrase = None

        # 1) Direct phrase after "of" / "for" / "about" / "purchase" / "buy"
        m_prod = re.search(
            r"(?:of|for|about|inventory of|demand for|forecast for|purchase|buy)\s+(?:\d+\s+units?\s+of\s+)?([a-z0-9][a-z0-9\s\-']{2,45}?)(?=\s+(?:within|in|under|with|at|to|from)\b|\s*\?|\s*$)",
            q_low,
        )
        candidate_phrases = []
        if m_prod:
            cand = m_prod.group(1).strip()
            if cand not in {
                "a new deal", "new deal", "deal", "it", "this", "that", "stock",
                "inventory", "units", "delivery", "a product", "any product",
            }:
                candidate_phrases.append(cand)

        # 2) Direct featured product name in query
        featured = self.tools._list_featured_products(limit=25)
        for fp in featured:
            if fp["product_name"].lower() in q_low:
                prod_match = fp
                match_phrase = fp["product_name"]
                break

        # 3) Try candidate phrases via _resolve_product_and_category (handles categories & synonyms)
        if not prod_match:
            for cand in candidate_phrases:
                res = self.tools._resolve_product_and_category(product_query=cand)
                if res.get("found"):
                    prod_match = res["primary_product"]
                    match_phrase = cand
                    break

        # 4) Scan category synonyms directly anywhere in query (e.g. "fitness product suppliers", "mens wears")
        if not prod_match:
            for syn_key in sorted(CATEGORY_SYNONYMS.keys(), key=len, reverse=True):
                if re.search(rf"\b{re.escape(syn_key)}\b", q_norm):
                    res = self.tools._resolve_product_and_category(product_query=syn_key)
                    if res.get("found"):
                        prod_match = res["primary_product"]
                        match_phrase = syn_key
                        break

        # 5) Context pronoun fallback (strict word boundaries so "it" never matches "reliability")
        if not prod_match and re.search(
            r"\b(?:it|this product|that product|the product|same product|that item)\b", q_low
        ):
            if sess.context.get("last_product_id"):
                prod_match = self.tools._resolve_product(product_id=sess.context["last_product_id"])

        return {
            "quantity": qty,
            "delivery_days": days,
            "budget": budget,
            "request_id": req_id,
            "supplier_query": supplier_query,
            "named_suppliers": named_suppliers,
            "location_query": location_query,
            "product": prod_match,
            "match_phrase": match_phrase,
            "explicit_product_phrase": candidate_phrases[0] if candidate_phrases else None,
        }

    def _run_local_tool_orchestrator(
        self,
        query: str,
        user: dict,
        sess: ChatSessionState,
    ) -> tuple[str, list[str], Optional[dict], list[dict]]:
        q = query.lower().strip()
        ent = self._extract_entities(query, sess)
        used_tools: list[str] = []
        pending_action: Optional[dict] = None
        quick_actions: list[dict] = []

        # 1. Follow-up comparison on previously recommended suppliers ("why is the first one better", "compare them")
        if sess.context.get("last_top_suppliers") and any(
            k in q for k in ["first one", "1st one", "second one", "third one", "why is it better", "why is the first", "better than"]
        ):
            tops = sess.context["last_top_suppliers"]
            first = tops[0]
            lines = [f"### Why **{first['supplier_name']}** Is Recommended Over Alternatives\n"]
            if sess.context.get("last_comparison_summary"):
                lines.append(sess.context["last_comparison_summary"] + "\n")
            lines.append("**Detailed Breakdown of Top Candidates:**")
            for idx, s in enumerate(tops, 1):
                cost_str = f"₹{s['estimated_unit_cost']:,.2f}/unit" if s.get("estimated_unit_cost") else "Unavailable (no product selected)"
                delay_str = f"{s['delay_rate_pct']}%" if s.get("delay_rate_pct") is not None else "N/A"
                lines.append(
                    f"- **#{idx} {s['supplier_name']}** ({s['location']}) — AI Fit **{s['ai_fit_score']}/100** | "
                    f"Reliability **{s['reliability_score']}%** | Lead Time **{s['average_lead_time']}d** | "
                    f"Risk **{round(s['supplier_risk_score']*100, 1)}% ({s['risk_level']})** | "
                    f"Delay Rate **{delay_str}** | Est. Cost **{cost_str}**"
                )
            lines.append(
                "\nUnlike picking the cheapest option alone, the AI Fit Score balances **Reliability (30%)**, "
                "**Lead Time Match (25%)**, **Order Risk (25%)**, **Capacity Buffer (10%)**, and **Quality Score (10%)**."
            )
            return "\n".join(lines), ["compare_suppliers(context)"], None, []

        # 2. Deal creation intent (smart interactive flow)
        is_deal_intent = any(
            k in q for k in ["create a new deal", "create deal", "new deal", "purchase ", "buy ", "place order", "create procurement", "start a deal"]
        )
        if is_deal_intent and not any(k in q for k in ["best supplier", "find supplier", "recommend supplier"]):
            prod = ent["product"]
            # Use context product if user says "create a deal for it"
            if not prod and sess.context.get("last_product_id") and re.search(r"\b(?:it|that|this|same)\b", q):
                prod = self.tools._resolve_product(product_id=sess.context["last_product_id"])

            qty = ent["quantity"] or (sess.context.get("last_quantity") if prod and sess.context.get("last_product_id") == prod["product_id"] else None)
            days = ent["delivery_days"] or (sess.context.get("last_delivery_days") if prod and sess.context.get("last_product_id") == prod["product_id"] else None)

            res = self._execute_tool(
                "prepare_deal_confirmation",
                {
                    "product_id": prod["product_id"] if prod else None,
                    "product_query": ent.get("explicit_product_phrase") if not prod else None,
                    "quantity": qty,
                    "required_delivery_days": days,
                    "supplier_query": ent["supplier_query"],
                    "initial_offer_price": ent["budget"],
                },
                user,
                sess,
            )
            used_tools.append("prepare_deal_confirmation")

            if res.get("role_blocked"):
                return res["message"], used_tools, None, []

            if not res.get("ready"):
                lines = [
                    "I'd be happy to help you create a new procurement deal! Here's what I still need:",
                    f"- **Missing details:** {', '.join(res.get('missing_fields', []))}",
                ]
                if res.get("resolved_product"):
                    p = res["resolved_product"]
                    lines.append(f"- **Selected Product:** {p['product_name']} (Unit Cost ₹{p['unit_cost']:,.2f}, Available Stock: {p['available_quantity']:,})")
                if res.get("sample_products"):
                    lines.append(f"- **Available catalog products include:** {', '.join(res['sample_products'])}")
                lines.append("\nTry telling me something like: *\"Purchase 500 units of Industrial Sensor within 10 days.\"*")
                return "\n".join(lines), used_tools, None, [{"label": "Open Procurement Form", "page": "new_procurement"}]

            pa = res["pending_action"]
            inv = res.get("inventory_status") or {}
            risk = res.get("ml_delivery_risk") or {}
            lines = [
                f"I have analyzed your deal request for **{pa['quantity']:,} units of {pa['product_name']}** within **{pa['required_delivery_days']} days**:",
                f"- **Recommended Supplier:** {pa['supplier_name']} (selected by AI Fit & Risk balance)",
                f"- **Warehouse Stock:** {inv.get('available_quantity', 'N/A')} units available ({inv.get('stockout_risk', 'N/A')} stockout risk; shortfall: {inv.get('shortfall', 0)} units)",
                f"- **ML Delivery Risk:** {round(risk.get('risk_probability', 0)*100, 1)}% ({risk.get('risk_level', 'N/A')})" if risk else "- **ML Delivery Risk:** Unavailable",
                f"- **Opening Offer Price:** ₹{pa['initial_offer_price']:,.2f}/unit (Max AI Negotiation Ceiling: ₹{pa['maximum_price']:,.2f}/unit)",
                "\nPlease review the **Confirm New Deal** card below and click **Confirm** to submit it to the procurement & negotiation engine.",
            ]
            return "\n".join(lines), used_tools, pa, []

        # 3. Project architecture / general system explanation
        if any(
            k in q
            for k in [
                "architecture", "how does the complete", "how does the system", "role of each agent",
                "what is the role of", "how does the forecasting model", "how does the risk prediction model",
                "how are suppliers selected", "how does the negotiation coordinator", "how is the final decision",
                "multi-agent supply chain workflow", "how multi-agent negotiation works",
            ]
        ):
            info = self._execute_tool("get_project_architecture_info", {"topic": query}, user, sess)
            used_tools.append("get_project_architecture_info")
            lines = [f"### {info['project_name']} — System Architecture\n"]
            for ag in info["agents"]:
                lines.append(f"- **{ag['name']}:** {ag['role']}")
            lines.append(f"\n**Database:** `{info['database']}`")
            lines.append(
                "\n**End-to-End Flow:** Order Request → **Risk Agent** (DataCo ML) + **Supplier Agent** (100 suppliers) + "
                "**Demand Agent** (HistGradientBoosting) + **Inventory Agent** (MySQL stock) → **Decision Agent** "
                "(`0.60 * delivery_risk + 0.40 * supplier_risk`) → **Negotiation Agent** (up to 5 rounds with turn enforcement) → Confirmed Order & Audit Log."
            )
            return "\n".join(lines), used_tools, None, []

        # 4. Negotiations & Agent Decisions ("latest negotiation", "best offer", "why did coordinator select", "negotiation messages")
        if any(
            k in q
            for k in [
                "negotiation", "negotiate", "best offer", "coordinator", "decision agent",
                "inventory agent recommend", "risk agent identify", "final decision", "agent log",
            ]
        ):
            neg_res = self._execute_tool("get_negotiation_status", {"request_id": ent["request_id"], "limit": 5}, user, sess)
            dec_res = self._execute_tool("get_agent_decisions", {"request_id": ent["request_id"], "limit": 5}, user, sess)
            used_tools.extend(["get_negotiation_status", "get_agent_decisions"])

            lines = ["### Multi-Agent Negotiations & Coordinator Decisions\n"]
            proc_decs = dec_res.get("procurement_decisions") or []
            if proc_decs:
                top_d = proc_decs[0]
                del_r = f"{round(float(top_d['delivery_risk'])*100, 1)}%" if top_d.get("delivery_risk") is not None else "N/A"
                sup_r = f"{round(float(top_d['supplier_risk'])*100, 1)}%" if top_d.get("supplier_risk") is not None else "N/A"
                comb_r = f"{round(float(top_d['combined_risk'])*100, 1)}%" if top_d.get("combined_risk") is not None else "N/A"
                lines.append(
                    f"**Latest Coordinator Selection (Request #{top_d['request_id']}):**\n"
                    f"- **Product & Order:** {top_d['product_name']} × {top_d['quantity']} units (within {top_d['required_delivery_days']} days)\n"
                    f"- **Selected Supplier:** {top_d.get('supplier_name') or 'Unassigned'} (Reliability: {top_d.get('reliability_score', 'N/A')}%, Avg Lead Time: {top_d.get('average_lead_time', 'N/A')}d)\n"
                    f"- **Agent Risk Synthesis:** Delivery Risk **{del_r}** (Risk Agent) + Supplier Risk **{sup_r}** (Supplier Agent) → Combined Risk **{comb_r}** → Decision **`{top_d.get('decision')}`** (Status: `{top_d.get('status')}`)"
                )

            if neg_res.get("best_supplier_offer"):
                bo = neg_res["best_supplier_offer"]
                lines.append(
                    f"\n**Best Recorded Supplier Offer:** Request #{bo['request_id']} ({bo['product_name']}) from **{bo['supplier_name']}** "
                    f"@ **₹{float(bo['unit_price']):,.2f}/unit** for {bo['delivery_days']} days (`{bo['action']}`)."
                )

            msgs = neg_res.get("latest_negotiation_messages") or []
            if msgs:
                lines.append("\n**Recent Negotiation Messages:**")
                for m in msgs[-4:]:
                    lines.append(f"- [{m['sender_type']} · {m['message_type']}] {m['message_text']}")
            else:
                lines.append("\nNo negotiation messages found for your account scope.")

            final_decs = dec_res.get("recent_decisions") or []
            if final_decs:
                fd = final_decs[0]
                lines.append(
                    f"\n**Latest Finalized Decision (#{fd['decision_id']}):** {fd.get('product_name')} via **{fd.get('supplier_name')}** "
                    f"at ₹{float(fd['final_price']):,.2f}/unit ({fd['expected_delivery_days']}d) — *{fd['decision_reason']}*"
                )

            if neg_res.get("recent_negotiations"):
                rid = neg_res["recent_negotiations"][0]["request_id"]
                quick_actions = [{"label": f"View Negotiation #{rid}", "page": "negotiation", "param": rid}]
            return "\n".join(lines), used_tools, None, quick_actions

        # 5. Supplier Recommendation / Comparison (MOST IMPORTANT)
        if any(
            k in q
            for k in [
                "best supplier", "find supplier", "recommend supplier", "compare supplier",
                "top supplier", "which supplier", "suitable supplier", "highest reliability",
                "most reliable supplier", "fastest supplier", "suppliers for", "supplier for",
                "suppliers in ", "supplier in ", "compare ",
            ]
        ):
            # Side-by-side comparison of two named suppliers ("compare Supplier Alpha and Supplier Beta")
            if len(ent.get("named_suppliers") or []) >= 2:
                rows = []
                for ns in ent["named_suppliers"][:3]:
                    sp = self._execute_tool("get_supplier_performance", {"supplier_query": ns}, user, sess)
                    if sp.get("found"):
                        rows.append(sp["supplier"])
                used_tools.append("get_supplier_performance")
                if len(rows) >= 2:
                    lines = [
                        f"### Side-by-Side Supplier Comparison\n",
                        "| Supplier | Location | Reliability | Avg Lead Time | Capacity | Delay Rate | Risk Score |",
                        "|---|---|---|---|---|---|---|",
                    ]
                    for r in rows:
                        dr = f"{r['delay_rate_pct']}%" if r.get("delay_rate_pct") is not None else "N/A"
                        lines.append(
                            f"| **{r['supplier_name']}** | {r['location']} | {r['reliability_score']}% | "
                            f"{r['average_lead_time']}d | {r['capacity']:,} | {dr} | {round(r['configured_risk_score']*100, 1)}% |"
                        )
                    best_named = max(rows, key=lambda x: (x["reliability_score"], -x["configured_risk_score"], -x["average_lead_time"]))
                    lines.append(
                        f"\n**Overall Leader:** **{best_named['supplier_name']}** offers the strongest balance with "
                        f"{best_named['reliability_score']}% reliability, {best_named['average_lead_time']}d lead time, and "
                        f"{round(best_named['configured_risk_score']*100, 1)}% risk."
                    )
                    return "\n".join(lines), used_tools, None, []

            # Simple "highest reliability" / "fastest" / "highest capacity" ranking
            if any(k in q for k in ["highest reliability", "most reliable", "fastest supplier", "highest capacity"]) and not ent["product"] and not ent.get("match_phrase"):
                sort_by = "lead_time" if "fastest" in q else ("capacity" if "capacity" in q else "reliability")
                sup_res = self._execute_tool(
                    "get_suppliers",
                    {"sort_by": sort_by, "search": ent.get("location_query"), "limit": 5},
                    user,
                    sess,
                )
                used_tools.append("get_suppliers")
                sups = sup_res.get("suppliers") or []
                if not sups:
                    return "No active suppliers found in the database.", used_tools, None, []
                lines = [
                    f"### Top Active Suppliers Ranked by {sort_by.replace('_', ' ').title()} ({len(sups)} of {sup_res['total_matching_suppliers']})\n",
                    "| Rank | Supplier | Location | Reliability | Avg Lead Time | Capacity | Historical Delay Rate | Risk Score |",
                    "|---|---|---|---|---|---|---|---|",
                ]
                for idx, s in enumerate(sups, 1):
                    dr = f"{s['delay_rate_pct']}%" if s.get("delay_rate_pct") is not None else "Unavailable"
                    lines.append(
                        f"| #{idx} | **{s['supplier_name']}** | {s['location']} | {s['reliability_score']}% | "
                        f"{s['average_lead_time']} days | {s['capacity']:,} | {dr} | {round(s['configured_risk_score']*100, 1)}% |"
                    )
                top1 = sups[0]
                lines.append(
                    f"\n**Top Leader:** **{top1['supplier_name']}** ({top1['location']}) — **{top1['reliability_score']}%** reliability, "
                    f"**{top1['average_lead_time']}d** lead time, **{top1['capacity']:,}** capacity, and **{round(top1['configured_risk_score']*100, 1)}%** configured risk."
                )
                return "\n".join(lines), used_tools, None, []

            prod = ent["product"]
            query_for_comp = ent.get("match_phrase")
            if not prod and sess.context.get("last_product_id") and re.search(r"\b(?:it|this|that|same)\b", q):
                prod = self.tools._resolve_product(product_id=sess.context["last_product_id"])
                query_for_comp = prod["product_name"] if prod else None

            # If user passed an explicit phrase that doesn't match any product or category
            if not prod and not ent.get("location_query") and ent.get("explicit_product_phrase"):
                sample = [p["product_name"] for p in self.tools._list_featured_products(6)]
                return (
                    f"I couldn't find a product or category matching **\"{ent['explicit_product_phrase']}\"** in `supply_chain_ai`.\n\n"
                    f"Available products/categories include: **{', '.join(sample)}**, plus DataCo categories such as "
                    "**Men's Clothing**, **Men's Footwear**, **Women's Apparel**, **Fitness Accessories**, **Cardio Equipment**, **Electronics**, and **Machinery**.",
                    ["get_product_details"],
                    None,
                    [],
                )

            comp_args: dict[str, Any] = {
                "quantity": ent["quantity"],
                "required_delivery_days": ent["delivery_days"],
                "max_budget_per_unit": ent["budget"],
                "location_query": ent.get("location_query"),
                "top_n": 3,
            }
            if query_for_comp:
                comp_args["product_query"] = query_for_comp
            elif prod:
                comp_args["product_id"] = prod["product_id"]

            comp = self._execute_tool("compare_suppliers", comp_args, user, sess)
            used_tools.append("compare_suppliers")

            tops = comp.get("top_suppliers") or []
            if not tops:
                return "No active suppliers matched your criteria in the database.", used_tools, None, []

            prod_info = comp.get("product")
            matched_cats = comp.get("matched_categories") or []
            matching_prods = comp.get("matching_products") or []
            cat_stats = comp.get("category_order_stats") or {}
            qty = comp["quantity_requested"]
            days = comp["required_delivery_days"]
            notes = []
            if comp.get("location_filter"):
                notes.append(f"filtered to {comp['location_filter']}")
            if comp.get("quantity_was_defaulted"):
                notes.append(f"defaulted qty to {qty} units")
            if comp.get("delivery_days_was_defaulted"):
                notes.append(f"defaulted delivery to {days} days")
            note_text = f" *({', '.join(notes)})*" if notes else ""

            is_category_query = comp.get("match_type") == "category" and matched_cats
            if is_category_query:
                header = f"### Top 3 Suppliers for **{', '.join(matched_cats)}** ({qty:,} units within {days} days){note_text}\n"
            elif prod_info:
                header = f"### Top 3 Supplier Recommendations for **{qty:,} units of {prod_info['product_name']}** within **{days} days**{note_text}\n"
            else:
                header = f"### Top 3 Overall Active Suppliers ({qty:,} units within {days} days){note_text}\n"

            lines = [header]

            if is_category_query and matching_prods:
                prod_list = ", ".join(
                    f"**{p['product_name']}** (₹{p['unit_cost']:,.2f}, stock {p['available_quantity']:,})"
                    for p in matching_prods[:4]
                )
                lines.append(f"**Matched Catalog Items:** {prod_list}\n")

            if cat_stats.get("total_orders", 0) > 0:
                lines.append(
                    f"**Historical Category Performance (`orders` table):** **{cat_stats['total_orders']:,}** orders | "
                    f"Historical Late Rate: **{cat_stats.get('late_rate_pct')}%** | "
                    f"Avg Delay: **{cat_stats.get('avg_delay_days')} days**\n"
                )

            lines.extend([
                "| Rank | Supplier | Avail. Qty / Cap | Est. Cost | Reliability | Delivery Perf. | Risk Level | Expected Delivery | Why Recommended |",
                "|---|---|---|---|---|---|---|---|---|",
            ])
            for idx, s in enumerate(tops, 1):
                avail_str = (
                    f"Stock {s['warehouse_available_quantity']:,} / Cap {s['capacity']:,}"
                    if s.get("warehouse_available_quantity") is not None
                    else f"Cap {s['capacity']:,}"
                )
                cost_str = (
                    f"₹{s['estimated_unit_cost']:,.2f}/u (₹{s['estimated_total_cost']:,.0f})"
                    if s.get("estimated_unit_cost") is not None
                    else "Select product for cost"
                )
                deliv_perf = (
                    f"{s['delay_rate_pct']}% delay · {s['average_quality_score']}% qual"
                    if s.get("delay_rate_pct") is not None
                    else "Unavailable"
                )
                lines.append(
                    f"| **#{idx}** | **{s['supplier_name']}** ({s['location']}) | {avail_str} | {cost_str} | "
                    f"{s['reliability_score']}% | {deliv_perf} | {s['risk_level']} ({round(s['supplier_risk_score']*100,1)}%) | "
                    f"{s['average_lead_time']}d (actual {s['average_actual_days']}d) | Fit **{s['ai_fit_score']}/100** — {s['recommendation_reason']} |"
                )

            hist_leaders = cat_stats.get("category_historical_leaders") or []
            if hist_leaders:
                lines.append("\n**Category-Specific Track Record in Historical `orders` (180k Dataset):**")
                for hl in hist_leaders:
                    lines.append(
                        f"- **{hl['supplier_name']}**: {hl['order_count']:,} orders in this category with "
                        f"**{hl['category_late_rate_pct']}%** historical late rate (avg order price ₹{hl.get('avg_order_price') or 0:,.2f})"
                    )

            if comp.get("ml_delivery_risk"):
                mr = comp["ml_delivery_risk"]
                lines.append(
                    f"\n**ML Delivery Risk (`HistGradientBoostingClassifier`):** "
                    f"**{round(mr['risk_probability']*100, 1)}% ({mr['risk_level']})** — {mr['recommendation']}"
                )
            if comp.get("comparison_summary"):
                lines.append(f"\n**Why #1 is Recommended:** {comp['comparison_summary']}")

            if not prod_info and not ent.get("location_query"):
                lines.append(
                    "\n*Tip: Ask for a specific product, category (e.g. **Men's Clothing**, **Fitness Accessories**, **Industrial Sensor**), "
                    "city (e.g. **Pune**, **Bengaluru**), quantity, or delivery deadline to get tailored pricing and category order history.*"
                )

            if user.get("role") == "CUSTOMER" and prod_info:
                quick_actions = [
                    {
                        "label": f"Prepare Deal with {tops[0]['supplier_name']}",
                        "prompt": f"Create a deal for {qty} units of {prod_info['product_name']} within {days} days with {tops[0]['supplier_name']}",
                    }
                ]
            return "\n".join(lines), used_tools, None, quick_actions

        # 6. Inventory Management
        if any(
            k in q
            for k in [
                "inventory", "stock", "stockout", "stock out", "enough", "low inventory",
                "excess", "overstock", "reorder", "how much should we purchase",
            ]
        ):
            prod = ent["product"]
            if not prod and sess.context.get("last_product_id") and re.search(r"\b(?:it|enough|this|that)\b", q):
                prod = self.tools._resolve_product(product_id=sess.context["last_product_id"])

            status_filter = None
            if any(k in q for k in ["low", "stockout", "shortage"]):
                status_filter = "LOW_STOCK"
            elif any(k in q for k in ["excess", "overstock", "surplus"]):
                status_filter = "EXCESS"

            inv_res = self._execute_tool(
                "get_inventory",
                {
                    "product_id": prod["product_id"] if prod else None,
                    "status_filter": status_filter,
                    "required_quantity": ent["quantity"],
                },
                user,
                sess,
            )
            used_tools.append("get_inventory")

            if prod and inv_res.get("found"):
                p = inv_res["product"]
                ev = inv_res.get("inventory_evaluation") or {}
                dc = inv_res.get("demand_context") or {}
                lines = [
                    f"### Inventory Status — **{p['product_name']}** (`{p['category']}`)\n",
                    f"- **On-Hand Stock:** {p['current_quantity']:,} units | **Reserved:** {p['reserved_quantity']:,} units | **Available:** **{p['available_quantity']:,} units**",
                    f"- **Safety Stock Threshold:** {p['safety_stock']:,} units | **Status:** `{p['stock_status']}`",
                ]
                if ent["quantity"]:
                    can_f = "Yes — sufficient on-hand stock" if ev.get("can_fulfill_from_stock") else f"No — shortfall of **{ev.get('shortfall', 0):,} units**"
                    lines.append(f"- **Can fulfill {ent['quantity']:,} units?** {can_f}")
                    lines.append(f"- **Stockout Risk:** `{ev.get('stockout_risk')}` — {ev.get('analysis_reason')}")
                    lines.append(f"- **Recommended Purchase / Reorder:** **{ev.get('recommended_reorder_quantity', 0):,} units**")
                if dc:
                    lines.append(
                        f"- **ML Demand Forecast Context:** {dc.get('predicted_daily_demand')} units/day "
                        f"(~{dc.get('predicted_monthly_demand')} units/30d, `{dc.get('demand_volatility')}` volatility)"
                    )
                return "\n".join(lines), used_tools, None, []

            items = inv_res.get("items") or []
            lines = [
                f"### Warehouse Inventory Overview ({inv_res.get('total_catalog_products', 0)} Catalog Products)\n",
                f"- **Low / Out-of-Stock Items:** {inv_res.get('low_or_stockout_count', 0)}",
                f"- **Excess Stock Items:** {inv_res.get('excess_stock_count', 0)}\n",
                "| Product | Category | Available | Reserved | Safety Stock | Status |",
                "|---|---|---|---|---|---|",
            ]
            for it in items[:10]:
                lines.append(
                    f"| **{it['product_name']}** | {it.get('category') or '—'} | {it['available_quantity']:,} | "
                    f"{it['reserved_quantity']:,} | {it['safety_stock']:,} | `{it['stock_status']}` |"
                )
            return "\n".join(lines), used_tools, None, []

        # 7. Supply Chain Risk Analysis, Risky Deals & Supplier Failure Mitigation
        if any(
            k in q
            for k in [
                "risk", "risky", "high-risk", "high risk", "delay", "fail", "fails", "mitigat", "backup", "disruption",
            ]
        ):
            prod = ent["product"]
            risk_res = self._execute_tool(
                "get_risk_predictions",
                {
                    "product_query": prod["product_name"] if prod else None,
                    "quantity": ent["quantity"],
                    "required_delivery_days": ent["delivery_days"],
                    "high_risk_only": "high" in q,
                    "supplier_query": ent["supplier_query"],
                },
                user,
                sess,
            )
            used_tools.append("get_risk_predictions")

            is_deals_query = any(k in q for k in ["deal", "deals", "order", "orders", "request", "requests"])
            target_deals = []
            lines = [
                "### Risky Deals & Delay Exposure Analysis\n"
                if is_deals_query
                else "### Supply Chain Risk & Mitigation Analysis\n"
            ]

            if risk_res.get("live_ml_risk_prediction"):
                lp = risk_res["live_ml_risk_prediction"]
                lines.append(
                    f"**Live ML Prediction ({lp['product']}):** **{round(lp['risk_probability']*100, 1)}% (`{lp['risk_level']}`)** — {lp['recommendation']}\n"
                )

            risky_deals = risk_res.get("risky_deals") or []
            req_risks = risk_res.get("procurement_risk_assessments") or []
            if is_deals_query:
                target_deals = risky_deals or req_risks
                if target_deals:
                    lines.append(f"**Flagged Risky / Rejected Deals ({len(risky_deals)} elevated or failed deals found):**")
                    lines.append("| Req # | Product | Qty / Days | Supplier | Delivery Risk | Combined Risk | Status | Risk Drivers |")
                    lines.append("|---|---|---|---|---|---|---|---|")
                    for rr in target_deals[:8]:
                        dr = f"{round(rr['delivery_risk']*100,1)}%" if rr.get("delivery_risk") is not None else "N/A"
                        cr = f"{round(rr['combined_risk']*100,1)}%" if rr.get("combined_risk") is not None else "N/A"
                        lines.append(
                            f"| **#{rr['request_id']}** | {rr['product_name']} | {rr['quantity']}u / {rr['required_delivery_days']}d | "
                            f"{rr.get('supplier_name') or 'Unassigned'} | {dr} | {cr} | `{rr.get('status')}` | {rr.get('risk_reasons')} |"
                        )
                else:
                    lines.append("No high-risk procurement deals were found in your current role scope.")

                hi_cats = risk_res.get("high_risk_categories") or []
                if hi_cats:
                    lines.append("\n**Highest-Risk Product Categories (`orders` historical late rate):**")
                    for hc in hi_cats[:5]:
                        lines.append(f"- **{hc['category']}**: **{hc['late_rate_pct']}%** late across {hc['order_count']:,} historical orders")

            hi_sups = risk_res.get("high_risk_suppliers") or []
            if hi_sups and (not is_deals_query or "supplier" in q or len(hi_sups) > 0):
                lines.append(f"\n**High-Risk Suppliers ({risk_res.get('high_risk_suppliers_count', len(hi_sups))} flagged):**")
                lines.append("| Supplier | Location | Reliability | Avg Lead Time | Historical Delay Rate | Risk Score |")
                lines.append("|---|---|---|---|---|---|")
                for s in hi_sups[:6]:
                    dr = f"{s['delay_rate_pct']}%" if s.get("delay_rate_pct") is not None else "N/A"
                    lines.append(
                        f"| **{s['supplier_name']}** | {s['location']} | {s['reliability_score']}% | "
                        f"{s['average_lead_time']}d | {dr} | {round(s['configured_risk_score']*100, 1)}% |"
                    )

            if not is_deals_query and req_risks:
                lines.append("\n**Procurement Requests & Delay Risk:**")
                for rr in req_risks[:4]:
                    dr = f"{round(rr['delivery_risk']*100,1)}%" if rr.get("delivery_risk") is not None else "N/A"
                    cr = f"{round(rr['combined_risk']*100,1)}%" if rr.get("combined_risk") is not None else "N/A"
                    lines.append(
                        f"- Request #{rr['request_id']} (**{rr['product_name']}**, {rr['quantity']}u / {rr['required_delivery_days']}d): "
                        f"Delivery Risk **{dr}**, Combined Risk **{cr}** (`{rr.get('risk_level') or 'N/A'}`) → `{rr.get('decision')}` ({rr.get('risk_reasons')})"
                    )

            backups = risk_res.get("mitigation_backup_suppliers") or []
            if (any(k in q for k in ["fail", "mitigat", "reduce", "backup"]) or is_deals_query) and backups:
                lines.append("\n**Mitigation & Low-Risk Backup Suppliers (`<= 8%` risk, `>= 95%` reliability):**")
                for b in backups[:3]:
                    lines.append(f"- **{b['supplier_name']}** ({b['location']}): {b['reliability_score']}% rel, {b['average_lead_time']}d lead time, {b['capacity']:,} cap")
                lines.append("- **Actions:** Re-route urgent deals to backup suppliers, extend tight delivery windows (+2 days), or split large batches.")

            if is_deals_query and target_deals:
                rid = target_deals[0]["request_id"]
                quick_actions = [{"label": f"Inspect Request #{rid}", "page": "negotiation", "param": rid}]

            return "\n".join(lines), used_tools, None, quick_actions

        # 8. Demand Forecasting (ML Model)
        if any(k in q for k in ["demand", "forecast", "predicted", "maintain", "increased demand"]):
            prod = ent["product"]
            if not prod and sess.context.get("last_product_id") and re.search(r"\b(?:it|this|that)\b", q):
                prod = self.tools._resolve_product(product_id=sess.context["last_product_id"])

            fc_res = self._execute_tool(
                "get_demand_forecast",
                {"product_id": prod["product_id"] if prod else None},
                user,
                sess,
            )
            used_tools.append("get_demand_forecast")

            if prod and fc_res.get("found"):
                fc = fc_res["forecast"]
                p = fc_res["product"]
                avp = fc_res.get("actual_vs_predicted")
                lines = [
                    f"### ML Demand Forecast — **{p['product_name']}** (`{fc['model_name']}`)\n",
                    f"- **Predicted Daily Demand:** **{fc['predicted_daily_demand']} units/day**",
                    f"- **Predicted Weekly / 30-Day Demand:** {fc['predicted_weekly_demand']} units/wk · **{fc['predicted_monthly_demand']} units/month**",
                    f"- **Demand Volatility:** `{fc['demand_volatility']}` — {fc['recommendation']}",
                    f"- **Recommended Stock to Maintain:** **{fc_res['recommended_stock_to_maintain']:,} units** (current available: {p['available_quantity']:,}, safety stock: {p['safety_stock']:,})",
                ]
                if avp:
                    lines.append(
                        f"- **Actual vs Predicted (`demand_features.csv`, {avp['match_source']}):** "
                        f"Latest actual `{avp['latest_actual_daily_demand']}`/day · 14d avg `{avp['avg_last_14_days_demand']}`/day · "
                        f"7d rolling `{avp['rolling_7_day_mean']}` vs 28d rolling `{avp['rolling_28_day_mean']}`."
                    )
                else:
                    lines.append("- **Actual Historical Comparison:** `demand_history` table has 0 rows; forecast uses `demand_features.csv` fallback.")
                return "\n".join(lines), used_tools, None, []

            fcs = fc_res.get("forecasts") or []
            lines = [
                f"### Demand Forecast Overview (`{fc_res.get('model_name', 'HistGradientBoostingRegressor')}`)\n",
                "| Product | Daily Forecast | Monthly Forecast | Volatility | Available Stock | Safety Stock |",
                "|---|---|---|---|---|---|",
            ]
            for f in fcs:
                lines.append(
                    f"| **{f['product_name']}** | {f['predicted_daily_demand']}/day | {f['predicted_monthly_demand']}/mo | "
                    f"`{f['demand_volatility']}` | {f['available_quantity']:,} | {f['safety_stock']:,} |"
                )
            return "\n".join(lines), used_tools, None, []

        # 9. Orders Lookup
        if any(k in q for k in ["order", "orders", "shipment", "confirmed"]):
            ord_res = self._execute_tool("get_orders", {"limit": 6}, user, sess)
            used_tools.append("get_orders")
            lines = [
                f"### Orders Summary (Role Scope: `{ord_res['scope_role']}`)\n",
                "**Database Order Status Breakdown:** "
                + ", ".join(f"`{k}`: {v:,}" for k, v in (ord_res.get("status_breakdown") or {}).items()),
                "\n**Most Recent Orders:**",
            ]
            for o in ord_res.get("recent_orders") or []:
                lines.append(
                    f"- **Order #{o['order_id']}** — {o.get('product_name') or 'N/A'} × {o.get('quantity')} units via "
                    f"**{o.get('supplier_name') or 'N/A'}** @ ₹{float(o.get('unit_price') or o.get('offered_price') or 0):,.2f} (`{o['status']}`)"
                )
            return "\n".join(lines), used_tools, None, [{"label": "View Orders Page", "page": "orders"}]

        # 10. Specific Supplier Lookup
        if ent["supplier_query"]:
            sp = self._execute_tool("get_supplier_performance", {"supplier_query": ent["supplier_query"]}, user, sess)
            used_tools.append("get_supplier_performance")
            if sp.get("found"):
                s = sp["supplier"]
                return (
                    f"### Supplier Profile — **{s['supplier_name']}** ({s['location']})\n"
                    f"- **Reliability:** {s['reliability_score']}% | **Avg Lead Time:** {s['average_lead_time']} days | **Capacity:** {s['capacity']:,} units\n"
                    f"- **Configured Risk:** {round(s['configured_risk_score']*100, 1)}% | **Historical Records:** {s['historical_records']}\n"
                    f"- **Historical Delay Rate:** {s['delay_rate_pct']}% | **Avg Actual Delivery:** {s['average_actual_days']}d | **Avg Quality:** {s['average_quality_score']}%",
                    used_tools,
                    None,
                    [],
                )

        # 11. Specific Product Lookup fallback
        if ent["product"]:
            p = ent["product"]
            sess.context["last_product_id"] = p["product_id"]
            sess.context["last_product_name"] = p["product_name"]
            return (
                f"### Product Details — **{p['product_name']}** (`{p['category']}`)\n"
                f"- **Unit Cost:** ₹{p['unit_cost']:,.2f}\n"
                f"- **Available Stock:** {p['available_quantity']:,} units (On-hand: {p['current_quantity']:,}, Reserved: {p['reserved_quantity']:,}, Safety Stock: {p['safety_stock']:,})\n"
                f"- **Stock Status:** `{p['stock_status']}`\n\n"
                "Ask me to **find the best supplier**, **forecast demand**, or **create a deal** for this product!",
                ["get_product_details"],
                None,
                [],
            )

        # 12. Helpful contextual fallback (no fabricated data)
        return (
            "I can help you inspect real data from `supply_chain_ai` and run the 7-agent & ML pipelines. Try asking:\n"
            "- **\"Find the best supplier for 500 units of Industrial Sensor within 10 days\"**\n"
            "- **\"Check inventory of Industrial Sensor\"** or **\"Which products have low inventory?\"**\n"
            "- **\"Show suppliers with high delivery risk\"**\n"
            "- **\"What is the predicted demand for Industrial Sensor?\"**\n"
            "- **\"Show the latest negotiation\"** or **\"Explain why the coordinator selected a supplier\"**\n"
            "- **\"Create a new deal for 200 units of Control Module within 7 days\"**",
            [],
            None,
            [],
        )
