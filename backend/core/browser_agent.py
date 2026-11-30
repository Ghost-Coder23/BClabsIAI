from django.utils import timezone

from .audit import record_execution_event
from .models import AgentExecution, AgentExecutionEvent
from .services.ai_provider import AIProviderError, generate_agent_response
from .services.browser_tools import BrowserToolError, parse_browser_plan, run_browser_plan, validate_browser_plan


def execute_browser_agent_task(celery_task, execution):
    """Plan with the configured model, gate write actions, then run approved Playwright steps."""
    try:
        if not execution.tool_plan:
            allowed_tools = [
                tool for tool in (execution.agent.allowed_tools or [])
                if isinstance(tool, str) and tool.startswith("browser.")
            ]
            if not allowed_tools:
                raise BrowserToolError("This agent has no browser tools enabled. Configure its allowed_tools first.")

            system_prompt = (
                "You are the BC Labs browser workflow planner. Convert the user's request into a "
                "small, deterministic browser action plan. Return ONLY valid JSON with this shape: "
                '{"goal":"short goal","actions":[{"tool":"browser.navigate","url":"https://..."}]}. '
                "Available tools and exact parameters: browser.navigate(url HTTPS), browser.click(text OR role+name), "
                "browser.fill(label OR placeholder, value), browser.select(label, value), "
                "browser.press(key), browser.wait(milliseconds), browser.extract_text(), browser.screenshot(), browser.print_pdf(). "
                "Do not invent URLs, page controls, record values, or success. Start with navigation only when "
                "a known URL is supplied in the request or task details. If the target application or required "
                "details are missing, return one browser.extract_text action only if already on a page; otherwise "
                "explain the missing information in a JSON goal and use no action is not permitted, so return "
                "a single browser.navigate only when a supplied URL exists. Use no more than 15 actions. "
                "Never include code, JavaScript, arbitrary selectors, shell commands, downloads, or file uploads. "
                "Actions that click, fill, select or press will require Chairman approval before execution."
            )
            user_prompt = (
                f"Project: {execution.task.project.name}\n"
                f"Task: {execution.task.title}\n"
                f"Task details: {execution.task.description}\n"
                f"User instruction: {execution.input_prompt}\n"
                f"Allowed tools: {', '.join(allowed_tools)}\n"
                "Return a valid JSON plan. Do not add markdown fences."
            )
            response, model, provider_name, usage = generate_agent_response(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=execution.agent.preferred_model
                if execution.agent.model_policy == "fixed" and execution.agent.preferred_model else None,
                agent=execution.agent,
                task=execution.task,
            )
            plan = parse_browser_plan(response, allowed_tools)
            execution.tool_plan = plan
            execution.provider = provider_name
            execution.model = model
            execution.routing_reason = usage.get("routing_reason", "")
            execution.prompt_tokens = usage.get("prompt_tokens", 0)
            execution.completion_tokens = usage.get("completion_tokens", 0)
            execution.total_tokens = usage.get("total_tokens", 0)
            execution.usage_reported = usage.get("usage_reported", False)
            execution.estimated_cost_usd = usage.get("estimated_cost_usd")
            execution.latency_ms = usage.get("latency_ms", 0)
            execution.output_text = f"Prepared browser plan: {plan['goal']}"
            if plan["requires_approval"] or execution.agent.autonomy_level == execution.agent.AutonomyLevel.APPROVAL_REQUIRED:
                execution.status = AgentExecution.Status.AWAITING_APPROVAL
                execution.started_at = None
                execution.finished_at = None
                execution.save(update_fields=[
                    "tool_plan", "provider", "model", "routing_reason", "prompt_tokens",
                    "completion_tokens", "total_tokens", "usage_reported", "estimated_cost_usd",
                    "latency_ms", "output_text", "status", "started_at", "finished_at", "updated_at",
                ])
                record_execution_event(
                    execution,
                    AgentExecutionEvent.EventType.AWAITING_APPROVAL,
                    "Browser plan is ready. Actions that can change application data require Chairman approval.",
                    details={"goal": plan["goal"], "tools": [item["tool"] for item in plan["actions"]]},
                )
                return execution.status
            execution.save(update_fields=[
                "tool_plan", "provider", "model", "routing_reason", "prompt_tokens",
                "completion_tokens", "total_tokens", "usage_reported", "estimated_cost_usd",
                "latency_ms", "output_text", "updated_at",
            ])
        else:
            allowed_tools = [
                tool for tool in (execution.agent.allowed_tools or [])
                if isinstance(tool, str) and tool.startswith("browser.")
            ]
            plan = validate_browser_plan(execution.tool_plan, allowed_tools)
            if (
                plan["requires_approval"] or
                execution.agent.autonomy_level == execution.agent.AutonomyLevel.APPROVAL_REQUIRED
            ) and not execution.approved_by_id:
                raise BrowserToolError("Chairman approval is required before these browser actions can run.")

        results = run_browser_plan(plan, execution.pk, execution.task.project_id)
        for item in results:
            step_failed = item.get("status") == "failed"
            record_execution_event(
                execution,
                AgentExecutionEvent.EventType.TOOL_FAILED if step_failed else AgentExecutionEvent.EventType.TOOL_COMPLETED,
                f"Browser step {item.get('step')} {item.get('tool')} {'failed' if step_failed else 'completed'}.",
                details={
                    "step": item.get("step"),
                    "tool": item.get("tool"),
                    "has_evidence": bool(item.get("evidence_path")),
                },
            )
        execution.tool_results = results
        failed = any(item.get("status") == "failed" for item in results)
        execution.status = AgentExecution.Status.FAILED if failed else AgentExecution.Status.SUCCEEDED
        execution.finished_at = timezone.now()
        execution.started_at = execution.started_at or timezone.now()
        execution.output_text = (
            f"Browser workflow stopped at step {next(item['step'] for item in results if item.get('status') == 'failed')}."
            if failed else f"Browser workflow completed {len(results)} action(s)."
        )
        if failed:
            failed_step = next(item for item in results if item.get("status") == "failed")
            execution.error_message = failed_step.get("error", "Browser action failed.")
        execution.save(update_fields=[
            "tool_results", "status", "finished_at", "started_at", "output_text",
            "error_message", "updated_at",
        ])
        record_execution_event(
            execution,
            AgentExecutionEvent.EventType.FAILED if failed else AgentExecutionEvent.EventType.SUCCEEDED,
            "Browser workflow stopped after an action failed." if failed else "Browser workflow completed.",
            details={
                "completed_steps": sum(item.get("status") == "completed" for item in results),
                "failed_steps": sum(item.get("status") == "failed" for item in results),
                "evidence_steps": [item["step"] for item in results if item.get("evidence_path")],
            },
        )
        if not failed and execution.task.status not in (execution.task.Status.DONE, execution.task.Status.CANCELLED):
            execution.task.status = execution.task.Status.IN_REVIEW
            execution.task.save(update_fields=["status", "updated_at"])
        return execution.status
    except AIProviderError as exc:
        execution.error_message = str(exc)
        record_execution_event(
            execution, AgentExecutionEvent.EventType.PROVIDER_ATTEMPT_FAILED,
            "AI browser planning provider failed.",
            details={"retryable": exc.retryable, "error": str(exc)[:500]},
        )
        if exc.retryable and celery_task.request.retries < celery_task.max_retries:
            execution.status = AgentExecution.Status.QUEUED
            execution.started_at = None
            execution.save(update_fields=["status", "started_at", "error_message", "updated_at"])
            record_execution_event(
                execution, AgentExecutionEvent.EventType.RETRY_SCHEDULED,
                "Browser planning will retry after a transient AI provider failure.",
            )
            raise celery_task.retry(exc=exc)
        execution.status = AgentExecution.Status.FAILED
        execution.finished_at = timezone.now()
        execution.save(update_fields=["status", "finished_at", "error_message", "updated_at"])
        record_execution_event(
            execution, AgentExecutionEvent.EventType.FAILED,
            "Browser workflow planning failed.",
            details={"error": str(exc)[:500]},
        )
        return execution.status
    except (BrowserToolError, Exception) as exc:
        execution.status = AgentExecution.Status.FAILED
        execution.finished_at = timezone.now()
        execution.error_message = str(exc)[:1000]
        execution.save(update_fields=["status", "finished_at", "error_message", "updated_at"])
        record_execution_event(
            execution, AgentExecutionEvent.EventType.FAILED,
            "Browser workflow could not be validated or executed.",
            details={"error": str(exc)[:500]},
        )
        return execution.status
