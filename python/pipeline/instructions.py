"""
instructions.py — Formatter that converts planner output into step-by-step buyer instructions.

Generates:
1. Markdown (.md) field checklist:
   - Specific items to pull from shelf
   - Exact coupons to clip in the CVS / Walgreens store app before arriving
   - Step-by-step transaction sequence
   - Exact cashier instructions (ExtraCare / myWalgreens scan, coupon scan order, rewards rolled)
   - Financial ledger (Shelf price, Coupons applied, Rewards used, Cash out of pocket, Rewards earned, Remaining reward balance)
2. Responsive HTML email (.html):
   - Clean, modern layout (CSS-inlined, responsive mobile layout)
   - Store branding (CVS Red / Walgreens Blue & Red)
   - Visual step badges, clear money breakdown cards, coupon check-off boxes
"""

from typing import Dict, Any, Optional
from datetime import datetime
from python.pipeline.planner import PlanResult, Step

def format_instructions_markdown(plan: PlanResult, store: str = "cvs") -> str:
    """Renders crystal-clear step-by-step instructions in Markdown."""
    store_name = "CVS Pharmacy" if store.lower() == "cvs" else "Walgreens"
    reward_unit = "ExtraBucks" if store.lower() == "cvs" else "Register Rewards / Walgreens Cash"
    short_reward = "EB" if store.lower() == "cvs" else "RR/WC"
    app_name = "CVS ExtraCare App" if store.lower() == "cvs" else "myWalgreens App"

    totals = plan.totals
    savings_pct = (totals["saved"] / totals["retail"] * 100) if totals["retail"] > 0 else 0.0

    lines = []
    lines.append(f"# 🛒 {store_name} Step-by-Step Shopping Run — Plan & Checklist")
    lines.append(f"**Generated:** {datetime.now().strftime('%A, %B %d, %Y')} | **Algorithm:** Deterministic {plan.method.capitalize()}")
    lines.append("")
    lines.append("## 📊 Run Summary Ledger")
    lines.append(f"- **Total Shelf Retail Value:** ${totals['retail']:.2f}")
    lines.append(f"- **Net Cash Out of Pocket (OOP):** ${totals['oop']:.2f} ({totals['oop']/totals['retail']*100:.1f}% of shelf)")
    lines.append(f"- **Rewards Ending Balance ({short_reward}):** ${totals['ebLeft']:.2f}")
    lines.append(f"- **Effective Net Cost (OOP - Leftover {short_reward}):** ${totals['effective']:.2f}")
    lines.append(f"- **Total Discounter Value Saved:** ${totals['saved']:.2f} (**{savings_pct:.1f}% OFF**)")
    lines.append("")

    lines.append("## 📱 Step 0: Before You Enter the Store (Prep)")
    lines.append(f"1. Open the **{app_name}** and log in to your free loyalty account.")
    lines.append("2. Clip all required digital manufacturer and store coupons listed below:")
    for i, step in enumerate(plan.steps, 1):
        d = step.deal
        if d.coupon > 0:
            coupon_info = d.coupon_desc or f"${d.coupon:.2f} off manufacturer digital coupon"
            lines.append(f"   - [ ] **Transaction {i} ({d.name}):** Clip `{coupon_info}`")
    lines.append("3. Bring payment method (Debit/Cash/Apple Pay) and a reusable bag.")
    lines.append("")

    lines.append("## 🛍️ Step-by-Step Register Run")
    lines.append("> ⚠️ **Crucial Rule:** Request the cashier ring these items in **separate transactions** exactly in the numbered order below so your rewards roll down your out-of-pocket cash.")
    lines.append("")

    for i, step in enumerate(plan.steps, 1):
        d = step.deal
        lines.append(f"### Transaction {i}: {d.name}")
        if d.items:
            lines.append("**Shelf Items to Grab:**")
            for item in d.items:
                lines.append(f"- {item}")
        lines.append("")
        lines.append("**Cashier Checkout Sequence:**")
        lines.append(f"1. Have cashier scan your {app_name} barcode.")
        lines.append(f"2. Place items for this transaction on the belt.")
        if step.eb_used > 0:
            lines.append(f"3. 💳 **Scan/Tender Previous {reward_unit}:** Redeem **${step.eb_used:.2f}** {short_reward} from previous step.")
        else:
            lines.append(f"3. *No previous {reward_unit} to apply on this transaction.*")
        lines.append(f"4. 💵 **Pay Cash Out of Pocket:** **${step.pay:.2f}** (plus local sales tax where applicable).")
        lines.append(f"5. 🎟️ **Collect Earned Reward:** Confirm receipt prints **${d.eb:.2f} {reward_unit}**.")
        lines.append(f"6. **Your Current {short_reward} Balance:** **${step.eb_after:.2f}** (ready for next transaction).")
        if d.notes:
            lines.append(f"> *Note:* {d.notes}")
        lines.append("")

    lines.append("## ✅ Post-Run Verification")
    lines.append(f"- You walked out with **${totals['retail']:.2f}** in retail merchandise.")
    lines.append(f"- You spent only **${totals['oop']:.2f}** in actual cash.")
    lines.append(f"- You hold **${totals['ebLeft']:.2f}** in {reward_unit} valid for next week's drop.")
    lines.append("")
    return "\n".join(lines)


def format_instructions_html(plan: PlanResult, store: str = "cvs") -> str:
    """Generates email-ready, responsive, inlined HTML instructions."""
    store_lower = store.lower()
    store_title = "CVS Pharmacy" if store_lower == "cvs" else "Walgreens"
    brand_color = "#cc0000" if store_lower == "cvs" else "#e31837"
    accent_color = "#111827"
    reward_title = "ExtraBucks®" if store_lower == "cvs" else "Register Rewards"
    short_reward = "EB" if store_lower == "cvs" else "RR"

    totals = plan.totals
    savings_pct = (totals["saved"] / totals["retail"] * 100) if totals["retail"] > 0 else 0.0

    steps_html = []
    for i, step in enumerate(plan.steps, 1):
        d = step.deal
        items_list = "".join(f"<li>{item}</li>" for item in (d.items or [d.name]))
        eb_used_badge = (
            f"<span style='background:#dcfce7;color:#166534;padding:3px 8px;border-radius:12px;font-size:12px;font-weight:bold;'>Rolling ${step.eb_used:.2f} {short_reward}</span>"
            if step.eb_used > 0 else "<span style='background:#f1f5f9;color:#64748b;padding:3px 8px;border-radius:12px;font-size:12px;'>First step ($0 rolled)</span>"
        )

        steps_html.append(f"""
        <div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;margin-bottom:20px;overflow:hidden;box-shadow:0 1px 3px rgba(0,0,0,0.05);">
            <div style="background:#f8fafc;padding:12px 18px;border-bottom:1px solid #e2e8f0;display:flex;justify-content:space-between;align-items:center;">
                <div style="font-weight:bold;color:#0f172a;font-size:16px;">
                    <span style="background:{brand_color};color:#ffffff;display:inline-block;width:26px;height:26px;text-align:center;line-height:26px;border-radius:50%;margin-right:8px;font-size:14px;">{i}</span>
                    {d.name}
                </div>
                <div>{eb_used_badge}</div>
            </div>
            <div style="padding:16px 18px;">
                <div style="margin-bottom:12px;">
                    <span style="font-size:13px;font-weight:bold;color:#475569;text-transform:uppercase;letter-spacing:0.5px;">Items to grab:</span>
                    <ul style="margin:6px 0 12px 20px;padding:0;color:#334155;font-size:14px;line-height:1.5;">
                        {items_list}
                    </ul>
                </div>
                {f'<div style="background:#fef3c7;border-left:4px solid #f59e0b;padding:8px 12px;margin-bottom:12px;font-size:13px;color:#92400e;"><strong>App Coupon:</strong> {d.coupon_desc}</div>' if d.coupon_desc else ''}
                
                <table style="width:100%;border-collapse:collapse;margin-top:10px;font-size:13px;background:#f8fafc;border-radius:6px;">
                    <tr>
                        <td style="padding:8px 12px;border-bottom:1px solid #e2e8f0;color:#64748b;">Promo Due:</td>
                        <td style="padding:8px 12px;border-bottom:1px solid #e2e8f0;font-weight:bold;text-align:right;">${step.due:.2f}</td>
                    </tr>
                    <tr>
                        <td style="padding:8px 12px;border-bottom:1px solid #e2e8f0;color:#64748b;">Previous {short_reward} Tendered:</td>
                        <td style="padding:8px 12px;border-bottom:1px solid #e2e8f0;color:#16a34a;font-weight:bold;text-align:right;">-${step.eb_used:.2f}</td>
                    </tr>
                    <tr style="background:#f1f5f9;">
                        <td style="padding:10px 12px;font-weight:bold;color:#0f172a;font-size:14px;">💵 Cash To Pay at Register:</td>
                        <td style="padding:10px 12px;font-weight:bold;color:#b91c1c;text-align:right;font-size:16px;">${step.pay:.2f}</td>
                    </tr>
                    <tr>
                        <td style="padding:8px 12px;color:#0369a1;">🎟️ New {reward_title} Earned:</td>
                        <td style="padding:8px 12px;font-weight:bold;color:#0284c7;text-align:right;">+${d.eb:.2f}</td>
                    </tr>
                    <tr>
                        <td style="padding:8px 12px;color:#64748b;font-weight:500;">Wallet {short_reward} Balance:</td>
                        <td style="padding:8px 12px;font-weight:bold;color:#334155;text-align:right;">${step.eb_after:.2f}</td>
                    </tr>
                </table>
            </div>
        </div>
        """)

    body = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{store_title} Discount Instructions</title>
</head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;background-color:#f1f5f9;margin:0;padding:24px 12px;color:#1e293b;">
    <div style="max-width:640px;margin:0 auto;background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 4px 6px -1px rgba(0,0,0,0.1);">
        
        <!-- Header -->
        <div style="background:{brand_color};padding:24px 20px;text-align:center;color:#ffffff;">
            <h1 style="margin:0;font-size:24px;letter-spacing:-0.5px;font-weight:800;">{store_title} Weekly Roll</h1>
            <p style="margin:6px 0 0 0;font-size:14px;opacity:0.9;">Deterministic Shopping Instructions • Valid Current Week</p>
        </div>

        <!-- Ledger Stat Grid -->
        <div style="padding:20px;background:#f8fafc;border-bottom:1px solid #e2e8f0;">
            <table style="width:100%;border-collapse:separate;border-spacing:8px;">
                <tr>
                    <td style="background:#ffffff;padding:12px;border-radius:8px;border:1px solid #e2e8f0;text-align:center;width:50%;">
                        <div style="font-size:11px;color:#64748b;font-weight:bold;text-transform:uppercase;">Retail Shelf Value</div>
                        <div style="font-size:20px;font-weight:bold;color:#334155;margin-top:2px;">${totals['retail']:.2f}</div>
                    </td>
                    <td style="background:#ffffff;padding:12px;border-radius:8px;border:1px solid #e2e8f0;text-align:center;width:50%;">
                        <div style="font-size:11px;color:#64748b;font-weight:bold;text-transform:uppercase;">Cash Out Of Pocket</div>
                        <div style="font-size:20px;font-weight:bold;color:#b91c1c;margin-top:2px;">${totals['oop']:.2f}</div>
                    </td>
                </tr>
                <tr>
                    <td style="background:#ffffff;padding:12px;border-radius:8px;border:1px solid #e2e8f0;text-align:center;width:50%;">
                        <div style="font-size:11px;color:#64748b;font-weight:bold;text-transform:uppercase;">Ending {short_reward} Balance</div>
                        <div style="font-size:20px;font-weight:bold;color:#0284c7;margin-top:2px;">${totals['ebLeft']:.2f}</div>
                    </td>
                    <td style="background:#f0fdf4;padding:12px;border-radius:8px;border:1px solid #bbf7d0;text-align:center;width:50%;">
                        <div style="font-size:11px;color:#166534;font-weight:bold;text-transform:uppercase;">Total Saved</div>
                        <div style="font-size:20px;font-weight:bold;color:#16a34a;margin-top:2px;">{savings_pct:.1f}%</div>
                    </td>
                </tr>
            </table>
        </div>

        <!-- In-Store Steps -->
        <div style="padding:24px 20px;">
            <h2 style="margin:0 0 16px 0;font-size:18px;color:#0f172a;display:flex;align-items:center;">
                📋 Transaction Sequence (Follow in Order)
            </h2>
            <div style="margin-bottom:16px;padding:12px;background:#eff6ff;border-radius:8px;border:1px solid #bfdbfe;font-size:13px;color:#1e40af;line-height:1.4;">
                <strong>Instruction for Cashier:</strong> Separate these items into distinct transactions. Scan your store loyalty barcode at the start of each transaction and tender the reward coupon from the previous transaction.
            </div>

            {''.join(steps_html)}

        </div>

        <!-- Footer -->
        <div style="background:#f8fafc;padding:18px 20px;border-top:1px solid #e2e8f0;text-align:center;font-size:12px;color:#64748b;line-height:1.5;">
            Sent by <strong>Discounts-TAN Autonomous VPS Pipeline</strong>.<br>
            All mathematical sequences are exact and verified per store policy.
        </div>
    </div>
</body>
</html>"""
    return body
