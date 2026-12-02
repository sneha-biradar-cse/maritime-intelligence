from fastapi import APIRouter, Body, Depends, HTTPException, Query

from backend.app.services import auth
from backend.app.services import incentive_engine as ie
from backend.app.services import incentive_rules as ir
from backend.app.services import incentive_proposal as ipr
from fastapi.responses import Response

router = APIRouter()


# ── Evidence-based Incentive Engine (used by the dashboard) ─────────────────────
@router.get("/revenue", summary="Estimated wharfage per cargo (NMPA tonnes x Scale of Rates), and what the coastal concession costs")
def get_incentive_revenue():
    return ie.get_revenue()


@router.get("/evidence", summary="What followed real incentives (before/after, against all major ports)")
def get_incentive_evidence():
    return ie.get_evidence()


@router.get("/opportunities", summary="Cargos losing share, with the wharfage at stake")
def get_incentive_opportunities():
    return ie.get_opportunities()


@router.get("/scenario", summary="Blanket discount vs rebate on extra volume: scenarios, break-even, optional costs")
def get_scenario(cargo: str = Query(...), discount_pct: float = Query(..., ge=0, lt=100), cost_per_t: float = Query(0.0, ge=0),
                 fixed_cost: float = Query(0.0, ge=0), low_response_pct: float = Query(2.0, ge=0, le=100),
                 target_t: float | None = Query(None, ge=0)):
    try:
        return ie.scenario(cargo, discount_pct, cost_per_t, fixed_cost, low_response_pct, target_t)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown cargo '{cargo}'. See /incentive/revenue.")


@router.get("/ppp-royalty", summary="PPP berths: container royalty estimate (laden TEU x royalty per TEU); coal terminal basis")
def get_ppp_royalty():
    return ie.get_ppp_royalty()


@router.get("/customer-wharfage", summary="Estimated wharfage by customer (traced customer tonnes x cargo rate)")
def get_customer_wharfage():
    return ie.get_customer_wharfage()


@router.get("/accounts-check", summary="Income per tonne NMPA actually earned (its budget accounts) against the rates used here")
def get_accounts_check():
    return ie.get_accounts_check()


@router.get("/schemes", summary="Incentive scheme register: drafts, reviews, approvals, observed results, audit trail")
def get_schemes():
    return ie.list_schemes()


@router.post("/schemes", summary="Save a scenario as a DRAFT scheme with eligibility check, baseline and slabs (no offer, no billing change)")
def post_scheme(cargo: str = Body(...), scope: str = Body(...), discount_pct: float = Body(...), start: str = Body(...),
                end: str = Body(...), budget_cap_rs: float = Body(0.0), customers: str = Body(""), conditions: str = Body(""),
                by: str = Body(""), baseline_method: str = Body("same_months_last_year"), baseline_years: int = Body(3),
                contractual_t: float | None = Body(None), tiers: list[dict] | None = Body(None),
                success_target_t: float | None = Body(None), stop_rule: str = Body(""), customer: str = Body(""),
                baseline_tonnes: float | None = Body(None), baseline_label: str = Body(""), baseline_detail: str = Body(""),
                commitment_t: float | None = Body(None), clawback_rule: str = Body(""), settlement: str = Body(""),
                user: dict | None = Depends(auth.current_user)):
    auth.require(user, auth.ACTION_ROLES["create_scheme"], "create a draft scheme")
    by = auth.actor(user, by)
    try:
        return ie.create_scheme(cargo, scope, discount_pct, start, end, budget_cap_rs, customers, conditions, by,
                                baseline_method, baseline_years, contractual_t, tiers, success_target_t, stop_rule,
                                customer, baseline_tonnes, baseline_label, baseline_detail, commitment_t, clawback_rule,
                                settlement)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown cargo '{cargo}'")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/schemes/{sid}/baseline", summary="New baseline version for a DRAFT scheme (earlier versions kept)")
def post_rebaseline(sid: str, method: str = Body(...), years: int = Body(3), contractual_t: float | None = Body(None),
                    reason: str = Body(""), by: str = Body(""), user: dict | None = Depends(auth.current_user)):
    auth.require(user, auth.ACTION_ROLES["rebaseline"], "change a baseline")
    try:
        return ie.rebaseline(sid, method, years, contractual_t, reason, auth.actor(user, by))
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown scheme '{sid}'")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/rules", summary="Tariff versions by date, who controls each charge, combination rule, baseline methods")
def get_rules():
    return {"tariff_versions": ir.TARIFF_VERSIONS, "charge_control": ir.CHARGE_CONTROL,
            "combination_rule": ir.COMBINATION_RULE, "known_benefits": ir.KNOWN_BENEFIT_PERIODS,
            "baseline_methods": ir.BASELINE_METHODS}


@router.get("/eligibility", summary="Check a proposed benefit before saving it: tariff version, charge control, identity, combination")
def get_eligibility(cargo: str = Query(...), start: str = Query(...), end: str = Query(...), customers: str = Query(""),
                    discount_pct: float | None = Query(None, ge=0, le=100)):
    custs = [c.strip() for c in customers.replace(";", ",").split(",") if c.strip()]
    return ir.check_eligibility(cargo, start, end, custs, ie._load_schemes(), [r["cargo"] for r in ie.get_revenue()["cargos"]],
                                discount_pct=discount_pct)


@router.get("/baseline", summary="Baseline tonnes for a cargo and months by a stated method (missing months block it)")
def get_baseline(cargo: str = Query(...), start: str = Query(...), end: str = Query(...),
                 method: str = Query("same_months_last_year"), years: int = Query(3), contractual_t: float | None = Query(None)):
    import pandas as pd
    if cargo not in ie.CARGO:
        raise HTTPException(status_code=404, detail=f"Unknown cargo '{cargo}'")
    months = [m.strftime("%Y-%m") for m in pd.date_range(pd.Timestamp(start).replace(day=1), pd.Timestamp(end).replace(day=1), freq="MS")]
    try:
        return ir.baseline(ie.CARGO[cargo]["keys"], months, method, years, contractual_t)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/schemes/{sid}", summary="Move a scheme to its next status, record an approval reference, or add a note")
def post_scheme_update(sid: str, status: str | None = Body(None), approval_reference: str | None = Body(None),
                       note: str = Body(""), by: str = Body(""), user: dict | None = Depends(auth.current_user)):
    if status:
        auth.require(user, auth.STATUS_ROLES.get(status, set()), f"move a scheme to '{status}'")
    else:
        auth.require(user, auth.ACTION_ROLES["scheme_note"], "add a note or approval reference")
    if approval_reference:
        auth.require(user, {"approver"}, "record an approval reference")
    try:
        return ie.update_scheme(sid, status, approval_reference, note, auth.actor(user, by))
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown scheme '{sid}'")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/tariff-comparison", summary="Published wharfage lines: NMPA vs Cochin (page references)")
def get_tariff_comparison():
    return ie.get_tariff_comparison()


@router.get("/cochin-schemes", summary="Cochin Port's incentive and concession notices, as design examples")
def get_cochin_schemes():
    return ie.get_cochin_schemes()


@router.get("/published-accounts", summary="NMPA's actual income by activity, 2023-24 and 2024-25 (Administration Report)")
def get_published_accounts():
    return ie.get_published_accounts()


def _proposal_args(customer, cargo, start, end, discount_pct, low_response_pct, target_extra_t, budget_cap_rs, baseline_method,
                   contractual_t, tier1_upto, tier1_pct, tier2_pct):
    tiers = [{"up_to_pct_above_baseline": tier1_upto, "rebate_pct": tier1_pct}, {"up_to_pct_above_baseline": None, "rebate_pct": tier2_pct}]
    return dict(customer=customer, cargo=cargo or None, start=start, end=end, discount_pct=discount_pct, tiers=tiers,
                low_response_pct=low_response_pct, target_extra_t=target_extra_t or None, budget_cap_rs=budget_cap_rs or None,
                baseline_method=baseline_method, contractual_t=contractual_t or None)


@router.get("/proposal/cargos", summary="A customer's cargos that have an NMPA wharfage rate")
def get_proposal_cargos(customer: str = Query(...)):
    return {"customer": customer, "cargos": ipr.priced_cargos_for(customer)}


@router.get("/proposal", summary="Deal desk: draft proposal for one customer and cargo (not an offer)")
def get_proposal(customer: str = Query(...), cargo: str = Query(""), start: str = Query("2026-12-01"), end: str = Query("2027-02-28"),
                 discount_pct: float = Query(10.0, ge=0, lt=100), low_response_pct: float = Query(5.0, ge=0),
                 target_extra_t: float = Query(0.0, ge=0), budget_cap_rs: float = Query(0.0, ge=0),
                 baseline_method: str = Query("same_months_last_year"), contractual_t: float = Query(0.0, ge=0),
                 tier1_upto: float = Query(10.0, gt=0), tier1_pct: float = Query(5.0, ge=0), tier2_pct: float = Query(10.0, ge=0)):
    try:
        return ipr.build_proposal(**_proposal_args(customer, cargo, start, end, discount_pct, low_response_pct, target_extra_t,
                                                   budget_cap_rs, baseline_method, contractual_t, tier1_upto, tier1_pct, tier2_pct))
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown customer '{customer}'")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/proposal.pdf", summary="Deal desk proposal as a one-page PDF")
def get_proposal_pdf(customer: str = Query(...), cargo: str = Query(""), start: str = Query("2026-12-01"), end: str = Query("2027-02-28"),
                     discount_pct: float = Query(10.0, ge=0, lt=100), low_response_pct: float = Query(5.0, ge=0),
                     target_extra_t: float = Query(0.0, ge=0), budget_cap_rs: float = Query(0.0, ge=0),
                     baseline_method: str = Query("same_months_last_year"), contractual_t: float = Query(0.0, ge=0),
                     tier1_upto: float = Query(10.0, gt=0), tier1_pct: float = Query(5.0, ge=0), tier2_pct: float = Query(10.0, ge=0)):
    try:
        p = ipr.build_proposal(**_proposal_args(customer, cargo, start, end, discount_pct, low_response_pct, target_extra_t,
                                                budget_cap_rs, baseline_method, contractual_t, tier1_upto, tier1_pct, tier2_pct))
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown customer '{customer}'")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    name = "".join(ch if ch.isalnum() else "_" for ch in customer)[:40]
    return Response(ipr.proposal_pdf(p), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="NMPA_draft_proposal_{name}.pdf"'})


@router.get("/kpis", summary="Baseline KPIs for the Incentive Engine (measured / pending NMPA data / estimated)")
def get_kpis():
    from backend.app.services import incentive_kpis as ik
    return ik.get_module_kpis()


@router.get("/seasonal-windows", summary="Quiet months per cargo: cost of a benefit in quiet months only vs all year; berth occupancy")
def get_seasonal_windows(discount_pct: float = Query(10.0, gt=0, lt=100)):
    return ie.get_seasonal_windows(discount_pct)


@router.get("/key-customers", summary="Protect key customers: wharfage at risk, warning signs, follow-up status")
def get_key_customers():
    return ie.get_key_customers()


@router.get("/actions", summary="Start here: this week's actions, role guide and glossary for NMPA's team")
def get_actions():
    from backend.app.services import incentive_actions as ia
    return ia.get_actions()


@router.get("/brief.pdf", summary="One-page Incentive brief for management")
def get_brief_pdf():
    from backend.app.services import incentive_actions as ia
    return Response(ia.brief_pdf(), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="NMPA_incentive_brief.pdf"'})


@router.post("/schemes/{sid}/amend", summary="Amend an Approved / Active scheme: old terms kept, back to Traffic review for re-approval")
def post_amend(sid: str, changes: dict = Body(...), reason: str = Body(""), by: str = Body(""),
               user: dict | None = Depends(auth.current_user)):
    auth.require(user, auth.ACTION_ROLES["amend"], "amend a scheme")
    try:
        return ie.amend_scheme(sid, changes, reason, auth.actor(user, by))
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown scheme '{sid}'")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/data-current", summary="What the Incentive Engine's figures rest on: latest month or date of each source")
def get_data_current():
    return ie.data_version()


@router.get("/waiver-coverage", summary="Ships and tonnes covered by the March 2026 crude/LPG waiver (daily reports)")
def get_waiver_coverage():
    return ie.get_waiver_coverage()


@router.get("/waiver-cost", summary="Wharfage waived under the March 2026 waiver, at the 2025-26 rates (upper estimate)")
def get_waiver_cost():
    return ie.waiver_cost()


@router.get("/iron-ore-rebate", summary="The iron ore export rebate in force: what public data shows, and its limits")
def get_iron_ore_rebate():
    return ie.iron_ore_rebate_monitor()


@router.get("/other-ports", summary="How other major ports design incentive schemes, by kind, against NMPA's own notices")
def get_other_ports():
    return ie.get_other_ports_schemes()


@router.get("/nmpa-notices", summary="NMPA's incentive notices held: scheme, terms, period, status")
def get_nmpa_notices():
    import pandas as pd
    d = pd.read_csv(ie.tmk.ROOT / "data" / "nmpa_incentive_notices.csv")
    return {"notices": d.astype(object).where(pd.notna(d), None).to_dict(orient="records")}


@router.get("/tariff-comparison-voc", summary="Published wharfage: NMPA vs VOC (Tuticorin), same year 2025-26")
def get_tariff_comparison_voc():
    return ie.get_tariff_comparison_voc()


# ── Improvements (Nov 2026): did it work, is it gamed, ship charges, one budget, settlement ─────────────────────
from backend.app.services import incentive_evaluation as iev      # noqa: E402
from backend.app.services import incentive_integrity as iig       # noqa: E402
from backend.app.services import incentive_portfolio as ipf       # noqa: E402
from backend.app.services import vessel_charges as vch            # noqa: E402


@router.get("/evaluate", summary="Did a discount work? NMPA against the other major ports over the same months")
def get_evaluate(cargo: str = Query(...), start: str = Query(...), end: str = Query(...),
                 rebate_cost_rs: float | None = Query(None, ge=0)):
    try:
        return iev.evaluate(cargo, start, end, rebate_cost_rs)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No peer-port comparison for '{cargo}'. Cargos: {sorted(iev.CARGO_GROUP)}")


@router.get("/integrity", summary="Checks for gaming: holding back, timing, related companies, relabelling, berth shift, easy baseline")
def get_integrity(cargo: str = Query(...), start: str = Query(...), end: str = Query(...), customer: str = Query(""),
                  baseline_t: float | None = Query(None, ge=0)):
    try:
        return iig.check(cargo, start, end, customer or None, baseline_t)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown cargo '{cargo}'")


@router.get("/vessel-charges", summary="Ship charges (port dues, pilotage, berth hire): inputs held and NMPA's ship-charge rebates priced")
def get_vessel_charges(usd_inr: float | None = Query(None, gt=0)):
    return vch.summary(usd_inr)


@router.get("/vessel-charges/call", summary="Ship charges for one call, from the Scale of Rates")
def get_vessel_call(grt: float = Query(..., gt=0), coastal: bool = Query(False), kind: str = Query("dry"),
                    hours: float = Query(24, ge=0), usd_inr: float | None = Query(None, gt=0), ballast: bool = Query(False)):
    try:
        return vch.call_cost(grt, coastal, kind, hours, usd_inr, ballast)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/portfolio", summary="All discounts together: total exposure against the port's income and the Board's cap; uptake")
def get_portfolio():
    return ipf.portfolio()


@router.get("/policy", summary="Board policy for discounts: total cap, stacking ceiling, clawback rule")
def get_policy():
    return {**ipf.policy(), "clawback_rules": ipf.CLAWBACK_RULES}


@router.post("/policy", summary="Set the Board policy (approver only)")
def post_policy(changes: dict = Body(...), user: dict | None = Depends(auth.current_user)):
    auth.require(user, auth.ACTION_ROLES["set_policy"], "set the incentive policy")
    try:
        return ipf.save_policy(changes, auth.actor(user, ""))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/schemes/{sid}/settlement", summary="Year-end settlement: rebate earned, commitment, shortfall, clawback")
def get_settlement(sid: str):
    rec = next((r for r in ie._load_schemes() if r["id"] == sid), None)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"Unknown scheme '{sid}'")
    return ipf.settlement(rec)


@router.get("/scheme-review", summary="Every NMPA scheme judged so far against the other major ports")
def get_scheme_review():
    from backend.app.services import incentive_scheme_review as sr
    return sr.get_scheme_review()


@router.get("/readiness-condition", summary="Calls that would qualify for a rebate tied to customer readiness")
def readiness_condition(customer: str | None = None, months: int = 6, max_wait_days: float = 0.0):
    from backend.app.services import incentive_scheme_review as sr
    return sr.readiness_condition(customer=customer or None, months=months, max_wait_days=max_wait_days)


# ---- Decision aids: growth check, schemes ending soon, Board note and trade notice drafts
@router.get("/growth-check", summary="How often NMPA's cargo grew enough in a year for a discount on all cargo to pay for itself")
def get_growth_check(cargo: str, discount_pct: float):
    from backend.app.services import incentive_decision_aids as da
    try:
        return da.growth_check(cargo, discount_pct)
    except (KeyError, ValueError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/expiring", summary="Schemes in force and approved schemes, with days left and a review pack")
def get_expiring():
    from backend.app.services import incentive_decision_aids as da
    return da.expiring_schemes()


_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@router.get("/schemes/{sid}/board-note.docx", summary="Draft Board agenda note (Word) for a scheme in the register")
def get_board_note(sid: str):
    from fastapi import Response
    from backend.app.services import incentive_decision_aids as da
    try:
        data = da.board_note_docx(sid)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No scheme {sid}")
    return Response(data, media_type=_DOCX, headers={"Content-Disposition": f'attachment; filename="{sid}_Board_agenda_note_DRAFT.docx"'})


@router.get("/schemes/{sid}/trade-notice.docx", summary="Draft trade notice (Word) for a scheme in the register")
def get_trade_notice(sid: str):
    from fastapi import Response
    from backend.app.services import incentive_decision_aids as da
    try:
        data = da.trade_notice_docx(sid)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No scheme {sid}")
    return Response(data, media_type=_DOCX, headers={"Content-Disposition": f'attachment; filename="{sid}_Trade_notice_DRAFT.docx"'})


# ---- Finance check: our wharfage estimates against NMPA's bills
@router.get("/finance-check", summary="Our wharfage estimates against NMPA's billed amounts (after Finance uploads them)")
def get_finance_check():
    from backend.app.services import finance_check as fck
    return fck.compare()


@router.post("/finance-billing", summary="Upload NMPA's billing (CSV text) for the finance check (Finance only)")
def post_finance_billing(csv_text: str = Body(..., embed=True), by: str = Body(""), user: dict | None = Depends(auth.current_user)):
    from backend.app.services import finance_check as fck
    auth.require(user, auth.ACTION_ROLES["finance_upload"], "upload NMPA's billing data")
    r = fck.save(csv_text, auth.actor(user, by))
    if not r["saved"]:
        raise HTTPException(status_code=422, detail=r["problems"])
    return r


@router.get("/competitor-watch", summary="New incentive and tariff notices at competitor ports (Cochin, VOC Tuticorin, Mormugao)")
def get_competitor_watch():
    from backend.app.services import competitor_watch as cw
    return cw.get_watch()


@router.get("/berth-check", summary="Room at this cargo's berths for the extra cargo a discount needs")
def get_berth_check(cargo: str, extra_pct: float):
    from backend.app.services import incentive_decision_aids as da
    try:
        return da.berth_check(cargo, extra_pct)
    except KeyError as e:
        raise HTTPException(status_code=400, detail=f"Unknown cargo {e}")


@router.get("/pool-simulation", summary="Shared budget pool: a fixed amount shared among customers by their extra cargo")
def get_pool_simulation(cargo: str, pool_crore: float = 2.0, cap_pct: float = 50.0):
    from backend.app.services import incentive_decision_aids as da
    try:
        return da.pool_simulation(cargo, pool_crore * 1e7, cap_pct)
    except KeyError as e:
        raise HTTPException(status_code=400, detail=f"Unknown cargo {e}")


# ---- Rebate claims: submitted -> verified -> approved -> paid (or rejected)
@router.get("/claims", summary="Rebate claims, by status and by scheme, with the schemes a claim can be made under")
def get_claims():
    from backend.app.services import incentive_claims as icl
    return icl.get_claims()


@router.post("/claims", summary="Submit a rebate claim (Traffic)")
def post_claim(scheme_ref: str = Body(...), customer: str = Body(...), period_from: str = Body(...), period_to: str = Body(...),
               claimed_tonnes: float = Body(...), claimed_rs: float = Body(...), note: str = Body(""), by: str = Body(""),
               user: dict | None = Depends(auth.current_user)):
    from backend.app.services import incentive_claims as icl
    auth.require(user, auth.ACTION_ROLES["claim_submit"], "submit a claim")
    try:
        return icl.submit(scheme_ref, customer, period_from, period_to, claimed_tonnes, claimed_rs, auth.actor(user, by), note)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/claims/{cid}/move", summary="Move a claim one step: Verified, Approved, Paid or Rejected")
def move_claim(cid: str, to: str = Body(...), amount_rs: float | None = Body(None), tonnes: float | None = Body(None),
               payment_ref: str = Body(""), note: str = Body(""), by: str = Body(""),
               user: dict | None = Depends(auth.current_user)):
    from backend.app.services import incentive_claims as icl
    if to not in icl.ACTION_FOR:
        raise HTTPException(status_code=422, detail=f"Unknown step: {to}")
    auth.require(user, auth.ACTION_ROLES[icl.ACTION_FOR[to]], f"mark a claim {to.lower()}")
    try:
        return icl.move(cid, to, auth.actor(user, by), amount_rs, tonnes, payment_ref, note, pilot=user is not None)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No claim {cid}")
    except (ValueError, PermissionError) as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/settlement-list", summary="Monthly settlement list for Finance: qualifying calls and exporters for NMPA's rebates")
def get_settlement_list(month: str | None = None):
    from backend.app.services import incentive_settlement as stl
    return stl.settlement_list(month)


@router.get("/cost-reference", summary="NMPA's published cargo-handling cost per tonne (budget documents), a cautious upper bound")
def get_cost_reference():
    from backend.app.services import incentive_decision_aids as da
    return da.cost_reference()


@router.get("/turnaround-benchmark", summary="New Mangalore's ship turnaround time against the other major ports (Ministry figures)")
def get_turnaround_benchmark():
    from backend.app.services import incentive_decision_aids as da
    return da.turnaround_benchmark()


@router.get("/approval-route", summary="Who approves what: NMPA-confirmed approval route and reference documents (nothing unconfirmed is enforced)")
def get_approval_route(decision: str | None = None, amount_rs: float | None = None):
    from backend.app.services import incentive_decision_aids as da
    return da.approval_route(decision, amount_rs)


@router.get("/charter-standards", summary="NMPA's Citizen's Charter service standards, with actual berth-day output")
def get_charter_standards():
    from backend.app.services import incentive_decision_aids as da
    return da.charter_standards()


# ---- Customer name review (Traffic confirms; nothing changes until an officer applies the decisions)
@router.get("/customer-names", summary="Customer name merges and proposals for Traffic to confirm, biggest cargo first, with evidence")
def get_customer_names():
    from backend.app.services import customer_names as cn
    return cn.review_list()


@router.post("/customer-names/decide", summary="Record a decision: same, different or not sure (changes no figure)")
def post_customer_name_decision(item_id: str = Body(...), choice: str = Body(...), note: str = Body(""), keep_name: str = Body(""),
                                by: str = Body(""), user: dict | None = Depends(auth.current_user)):
    from backend.app.services import customer_names as cn
    auth.require(user, auth.ACTION_ROLES["confirm_names"], "confirm customer names")
    try:
        return cn.decide(item_id, choice, auth.actor(user, by), note, keep_name)
    except KeyError:
        raise HTTPException(status_code=404, detail="That item is no longer in the list")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/customer-names/apply", summary="Apply the confirmed decisions to the customer name list (backup kept)")
def post_customer_names_apply(by: str = Body("", embed=True), user: dict | None = Depends(auth.current_user)):
    from backend.app.services import customer_names as cn
    auth.require(user, auth.ACTION_ROLES["confirm_names"], "apply customer name decisions")
    return cn.apply(auth.actor(user, by))


@router.get("/net-benefit", summary="Did each NMPA scheme pay for itself? Earned from extra cargo minus what it gave up")
def get_net_benefit():
    from backend.app.services import incentive_decision_aids as da
    return da.net_benefit_review()


@router.get("/compare-designs", summary="Compare scheme designs side by side for one cargo, discount and expected extra cargo")
def get_compare_designs(cargo: str, discount_pct: float, extra_pct: float = 5.0, pool_crore: float | None = None):
    from backend.app.services import incentive_decision_aids as da
    try:
        return da.compare_designs(cargo, discount_pct, extra_pct, pool_crore)
    except KeyError as e:
        raise HTTPException(status_code=400, detail=f"Unknown cargo {e}")


@router.get("/customer-sheet", summary="Customer call sheet: facts and suggested talking points for one customer")
def get_customer_sheet(customer: str):
    from backend.app.services import customer_sheet as cs
    try:
        return cs.sheet(customer)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No customer named {customer}")


@router.get("/customer-sheet.pdf", summary="Customer call sheet as a one-page PDF (made on request)")
def get_customer_sheet_pdf(customer: str):
    from fastapi.responses import Response
    from backend.app.services import customer_sheet as cs
    try:
        return Response(cs.sheet_pdf(customer), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="call_sheet_{customer.replace(" ", "_")}.pdf"'})
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No customer named {customer}")


# ---- NMPA circulars and trade notices (officer-added; automatic only after NMPA's permission is recorded)
@router.get("/nmpa-circulars", summary="NMPA circulars and trade notices, sorted by category, with what each affects")
def get_nmpa_circulars():
    from backend.app.services import nmpa_circulars as nc
    return nc.get_circulars()


@router.post("/nmpa-circulars", summary="Add an NMPA circular (Traffic)")
def post_nmpa_circular(title: str = Body(...), date: str = Body(""), url: str = Body(""), note: str = Body(""),
                       category: str | None = Body(None), by: str = Body(""), user: dict | None = Depends(auth.current_user)):
    from backend.app.services import nmpa_circulars as nc
    auth.require(user, auth.ACTION_ROLES["circulars"], "add NMPA circulars")
    try:
        return nc.add(title, date, url, auth.actor(user, by), note, category)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/nmpa-circulars/{cid}/done", summary="Mark an NMPA circular as looked at (Traffic)")
def post_nmpa_circular_done(cid: str, note: str = Body("", embed=True), by: str = Body("", embed=True),
                            user: dict | None = Depends(auth.current_user)):
    from backend.app.services import nmpa_circulars as nc
    auth.require(user, auth.ACTION_ROLES["circulars"], "close NMPA circulars")
    try:
        return nc.mark_done(cid, auth.actor(user, by), note)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No circular {cid}")


@router.post("/nmpa-circulars/permission", summary="Record NMPA's permission for automated reading of its website (Approver)")
def post_nmpa_permission(granted: bool = Body(...), reference: str = Body(""), by: str = Body(""),
                         user: dict | None = Depends(auth.current_user)):
    from backend.app.services import nmpa_circulars as nc
    auth.require(user, auth.ACTION_ROLES["record_permission"], "record NMPA's permission")
    try:
        return nc.record_permission(granted, auth.actor(user, by), reference)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/settlement-summary", summary="Qualifying rebate calls month by month (container rebate, Cape-size check)")
def get_settlement_summary():
    from backend.app.services import incentive_settlement as stl
    return stl.monthly_summary()


@router.get("/berth-room", summary="Room at each berth: NMPA's official 2025-26 tonnes and occupancy against NMPA's usable capacity")
def berth_room():
    from backend.app.services import incentive_decision_aids as da
    return da.berth_room()
