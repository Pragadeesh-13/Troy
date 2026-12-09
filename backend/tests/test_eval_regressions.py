"""Regressions discovered by the December live scenario evaluation."""
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from app import main
from app.config import settings
from app.mcp_server.tools_account import check_deletion_eligibility, request_account_deletion
from app.mcp_server.tools_security import process_privacy_request
from app.memory.store import init_memory_db, upsert_support_ticket, get_support_ticket
from simulator.seed import seed_crm_db


@pytest.mark.parametrize('user_id,email', [('usr_008b','ivan.hold@example.com'), ('usr_008','hannah.delete@example.com')])
def test_all_deletion_paths_respect_holds_and_unsettled_refunds(tmp_path,user_id,email):
    db=tmp_path/'crm.db';seed_crm_db(db_path=db,reset=True)
    assert not check_deletion_eligibility(user_id,db_path=db)['eligible']
    assert not request_account_deletion(user_id,'Customer requested',db_path=db)['scheduled']
    assert not process_privacy_request(email,'data_deletion','Customer requested',db_path=db)['processed']
    assert process_privacy_request(email,'data_export','Customer requested',db_path=db)['processed']


def test_explicit_resolution_confirmation_covers_non_password_scenarios(tmp_path,monkeypatch):
    monkeypatch.setattr(settings,'memory_db_path',tmp_path/'memory.db');init_memory_db()
    messages=[HumanMessage(content='My sync is broken'),AIMessage(content='The sync is healthy now; please verify.'),HumanMessage(content='It works now, all good'),AIMessage(content='Your issue is resolved.')]
    snap=SimpleNamespace(values={'messages':messages,'user_email':'devon.tech@example.com'},tasks=[])
    assert main._sync_after_customer_turn('sync-confirm',snap,'devon.tech@example.com','It works now, all good',None)
    assert get_support_ticket('sync-confirm')['status']=='resolved'


async def test_approval_does_not_close_failed_or_unverified_actions(tmp_path,monkeypatch):
    monkeypatch.setattr(settings,'memory_db_path',tmp_path/'memory.db');init_memory_db()
    upsert_support_ticket(thread_id='approval',user_email='alex.login@example.com',customer_name='Alex',category='account_auth',last_message='Unlock',status='awaiting_approval')
    before=SimpleNamespace(values={},tasks=[SimpleNamespace(interrupts=[SimpleNamespace(value={'tool_name':'unlock_account'})])])
    after=SimpleNamespace(values={'messages':[HumanMessage(content='Unlock my account'),ToolMessage(content=json.dumps({'unlocked':True}),name='unlock_account',tool_call_id='unlock'),AIMessage(content='Please try logging in.')],'user_email':'alex.login@example.com'},tasks=[])
    graph=SimpleNamespace(aget_state=AsyncMock(side_effect=[before,after]),ainvoke=AsyncMock())
    monkeypatch.setattr(main.app.state,'troy_graph',graph,raising=False)
    result=await main.resolve_approval('approval',main.ApprovalRequest(approved=True))
    assert not result['conversation_closed']
    assert get_support_ticket('approval')['status']=='active'


async def test_resume_after_named_human_specialist_reply(tmp_path,monkeypatch):
    monkeypatch.setattr(settings,'memory_db_path',tmp_path/'memory.db');init_memory_db()
    upsert_support_ticket(thread_id='handoff',user_email='nina.product@example.com',customer_name='Nina',category='product_enquiries',last_message='Need a quote',status='active')
    snap=SimpleNamespace(values={'user_email':'nina.product@example.com','messages':[HumanMessage(content='20 HomeKit hubs'),AIMessage(content='**[Jamie]** Provide the discounted total.',additional_kwargs={'human_operator':True})]},tasks=[])
    monkeypatch.setattr(main.app.state,'troy_graph',SimpleNamespace(aget_state=AsyncMock(return_value=snap)),raising=False)
    resumed=[]
    async def resume(*args):resumed.append(args)
    monkeypatch.setattr(main,'_resume_troy_from_context',resume)
    request=SimpleNamespace(state=SimpleNamespace(user={'role':'support'}))
    result=await main.toggle_troy_mode('handoff',main.TroyModeRequest(paused=False),request)
    import asyncio
    await asyncio.sleep(0)
    assert result['resumed_turn']
    assert resumed==[('handoff','nina.product@example.com','20 HomeKit hubs')]


def test_empty_stream_errors_are_actionable():
    assert 'retry' in main._stream_error_detail(TimeoutError()).lower()


def test_replacement_is_queued_without_inventing_delivery_date(tmp_path):
    from app.mcp_server.tools_orders import create_replacement_order, track_shipment
    db=tmp_path/'crm.db';seed_crm_db(db_path=db,reset=True)
    result=create_replacement_order('ord_302','Not received',db_path=db)
    tracking=track_shipment(result['replacement_order_id'],db_path=db)
    assert tracking['delivery_status']=='replacement_queued'
    assert tracking['estimated_delivery'] is None
    assert not tracking['automatic_monitoring']


async def test_handoff_model_turn_is_directed_to_customer_without_fabricating_history(tmp_path,monkeypatch):
    from langgraph.checkpoint.memory import InMemorySaver
    from app.agent.graph import build_troy_graph
    monkeypatch.setattr(settings,'memory_db_path',tmp_path/'memory.db');init_memory_db()
    class Model:
        def bind_tools(self,tools):return self
        async def ainvoke(self,messages):
            assert isinstance(messages[-1],HumanMessage)
            assert 'Internal handoff instruction' in messages[-1].content
            return AIMessage(content='The total for 20 hubs after the 15% discount is $4,233.')
    graph=build_troy_graph(InMemorySaver(),llm_factory=Model)
    result=await graph.ainvoke({'messages':[HumanMessage(content='20 HomeKit hubs'),AIMessage(content='**[Jamie]** Confirmed 20 units; provide a quote.',additional_kwargs={'human_operator':True})],'user_email':'nina.product@example.com'},config={'configurable':{'thread_id':'handoff-model'}})
    assert len(result['messages'])==3
    assert all('Internal handoff instruction' not in str(message.content) for message in result['messages'])
