"""Separate real city meal risk from unpaid salaries and after-meal receipts."""

from remake import logistics


def project(state, plan, key):
    city = state.cities[key]
    b = plan.budgets[key]
    f = plan.cities[key]
    stock = max(0, city.grain - b["reserved_grain"])
    rows = []
    for ahead, (production, combined, cargo) in enumerate(f.timeline, 1):
        close = ((state.day - 1) // 10 + ahead) % 3 == 0
        wage = b["wage_grain"] if close else 0
        meal = combined - wage
        before = min(
            logistics.LIMIT, stock + f.wharf_receipts.get(ahead, 0) + production
        )
        paid = min(before, meal)
        wage_paid = min(before - paid, wage)
        stock = min(logistics.LIMIT, before - paid - wage_paid + cargo)
        rows.append(
            dict(
                ahead=ahead,
                meal_turn=state.turn + ahead - 1,
                before=before,
                meal=meal,
                paid=paid,
                missing=meal - paid,
                harvest=production,
                wharf_before=f.wharf_receipts.get(ahead, 0),
                reliable_after=cargo,
                wages=wage,
                wage_paid=wage_paid,
                closing=stock,
            )
        )
    return rows
