#!/usr/bin/env python3
"""
cli.py — Discounts-TAN Automation Command-Line Interface.

Commands:
  pull           Fetch/load current week's deals for CVS or Walgreens.
  plan           Run deterministic math engine and output sequence & stats.
  instructions   Generate buyer instructions (Markdown or HTML).
  send-email     Dispatch or dry-run weekly instructions email to subscribers.
  run-weekly     End-to-end automated pipeline (pull -> plan -> instructions -> dispatch).
"""

import sys
import os
import argparse
import json
from pathlib import Path

# Ensure root directory is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv(BASE_DIR / ".env")
except ImportError:
    # Basic fallback dotenv parser if python-dotenv not installed
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))

from python.pipeline.planner import Deal, plan_roll
from python.pipeline.deal_puller import DealPuller
from python.pipeline.instructions import format_instructions_markdown, format_instructions_html
from python.pipeline.emailer import Emailer

def cmd_pull(args):
    print(f"\n📥 Pulling weekly deals for store: {args.store.upper()}...")
    puller = DealPuller()
    deals = puller.pull_deals(store=args.store, snapshot_file=args.snapshot)
    print(f"✅ Successfully loaded {len(deals)} verified deals.")
    print("\nDeal List:")
    for d in deals:
        print(f" - [{d.id}] {d.name} | Retail: ${d.retail:.2f} | Promo: ${d.promo:.2f} | Coupon: ${d.coupon:.2f} | Earn: ${d.eb:.2f} EB/RR")
    print(f"\nCached deal data saved to data/deals/{args.store}_current_deals.json\n")

def cmd_plan(args):
    print(f"\n🧮 Running deterministic roll planner for {args.store.upper()} (Basket: {args.basket})...")
    puller = DealPuller()
    baskets = puller.get_preset_baskets(store=args.store)
    
    if args.basket in baskets:
        deals = baskets[args.basket]
    else:
        # Check if basket is all
        deals = puller.pull_deals(store=args.store)

    plan = plan_roll(deals)
    t = plan.totals
    savings_pct = (t['saved'] / t['retail'] * 100) if t['retail'] > 0 else 0

    print(f"\n🎯 Plan Method: {plan.method.upper()} ({len(plan.steps)} transactions)")
    print(f"{'='*60}")
    print(f"Retail Shelf Value:  ${t['retail']:.2f}")
    print(f"Cash Out Of Pocket:  ${t['oop']:.2f} ({t['oop']/t['retail']*100:.1f}% of retail)")
    print(f"Rewards Ending Bal:  ${t['ebLeft']:.2f}")
    print(f"Effective Cost:      ${t['effective']:.2f}")
    print(f"Total Saved:         ${t['saved']:.2f} ({savings_pct:.1f}% OFF)")
    print(f"{'='*60}\n")

    print("Transaction Roll Sequence:")
    for i, s in enumerate(plan.steps, 1):
        print(f"  Step {i:2d}: {s.deal.name[:35]:<35} | Pay: ${s.pay:5.2f} (used ${s.eb_used:4.2f} EB) | Earn: ${s.deal.eb:4.2f} EB -> Bal: ${s.eb_after:5.2f}")
    print()

def cmd_instructions(args):
    print(f"\n📝 Generating instructions for {args.store.upper()} (Format: {args.format.upper()})...")
    puller = DealPuller()
    baskets = puller.get_preset_baskets(store=args.store)
    deals = baskets.get(args.basket, puller.pull_deals(store=args.store))
    plan = plan_roll(deals)

    out_dir = Path(args.output_dir or "output")
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.format.lower() == "md":
        content = format_instructions_markdown(plan, store=args.store)
        out_file = out_dir / f"{args.store}_instructions.md"
    else:
        content = format_instructions_html(plan, store=args.store)
        out_file = out_dir / f"{args.store}_instructions.html"

    out_file.write_text(content, encoding="utf-8")
    print(f"✅ Generated instructions saved to: {out_file} ({len(content)} bytes)\n")

def cmd_send_email(args):
    print(f"\n📧 Preparing email dispatch for {args.recipient} ({args.store.upper()})...")
    puller = DealPuller()
    deals = puller.pull_deals(store=args.store)
    plan = plan_roll(deals)

    html_content = format_instructions_html(plan, store=args.store)
    text_content = format_instructions_markdown(plan, store=args.store)
    subject = f"🛒 Your {args.store.upper()} Weekly Discount Shopping Run (Save {plan.totals['saved']/plan.totals['retail']*100:.0f}%)"

    emailer = Emailer()
    res = emailer.send_email(
        recipient=args.recipient,
        subject=subject,
        html_content=html_content,
        text_content=text_content,
        dry_run=args.dry_run
    )

    if res.success:
        print(f"✅ {res.message}")
        if res.preview_path:
            print(f"📁 Local preview available at: {res.preview_path}")
    else:
        print(f"❌ Error: {res.message}")
        sys.exit(1)

def cmd_run_weekly(args):
    print("\n" + "="*65)
    print("🚀 DISCOUNTS-TAN END-TO-END WEEKLY AUTOMATION PIPELINE")
    print("="*65)
    stores = ["cvs", "walgreens"] if args.store == "all" else [args.store]
    emailer = Emailer()

    for store in stores:
        print(f"\n--- [1/4] PULLING DEALS: {store.upper()} ---")
        puller = DealPuller()
        deals = puller.pull_deals(store=store)
        print(f"Fetched {len(deals)} verified deals.")

        print(f"\n--- [2/4] COMPUTING OPTIMAL DETERMINISTIC ROLL ---")
        plan = plan_roll(deals)
        t = plan.totals
        print(f"Optimal Result: ${t['retail']:.2f} retail -> ${t['oop']:.2f} cash OOP ({t['saved']:.2f} saved)")

        print(f"\n--- [3/4] GENERATING STEP-BY-STEP BUYER INSTRUCTIONS ---")
        md_text = format_instructions_markdown(plan, store=store)
        html_body = format_instructions_html(plan, store=store)

        out_dir = Path("output")
        out_dir.mkdir(exist_ok=True)
        (out_dir / f"weekly_{store}_instructions.md").write_text(md_text, encoding="utf-8")
        (out_dir / f"weekly_{store}_instructions.html").write_text(html_body, encoding="utf-8")
        print(f"Saved instructions to output/weekly_{store}_instructions.*")

        print(f"\n--- [4/4] SUBSCRIBER DISPATCH / LOCAL EXPORT ---")
        recipient = args.recipient or os.getenv("DEFAULT_RECIPIENT", "subscribers@discounts-tan.com")
        subject = f"🛒 Weekly {store.upper()} Step-by-Step Shopping Plan ({t['saved']/t['retail']*100:.0f}% Off)"
        
        res = emailer.send_email(
            recipient=recipient,
            subject=subject,
            html_content=html_body,
            text_content=md_text,
            dry_run=args.dry_run
        )
        print(f"Dispatch status: {res.message}")

    print("\n" + "="*65)
    print("🎉 WEEKLY PIPELINE COMPLETED SUCCESSFULLY!")
    print("="*65 + "\n")

def cmd_serve(args):
    from python.pipeline.server import run_server
    run_server(host=args.host, port=args.port)

def main():
    parser = argparse.ArgumentParser(
        description="Discounts-TAN Automation Pipeline CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # pull
    p_pull = subparsers.add_parser("pull", help="Pull current week's deals")
    p_pull.add_argument("--store", choices=["cvs", "walgreens"], default="cvs", help="Target store")
    p_pull.add_argument("--snapshot", type=str, default=None, help="Optional path to markdown snapshot")
    p_pull.set_defaults(func=cmd_pull)

    # plan
    p_plan = subparsers.add_parser("plan", help="Run deterministic roll planner")
    p_plan.add_argument("--store", choices=["cvs", "walgreens"], default="cvs", help="Target store")
    p_plan.add_argument("--basket", type=str, default="all", help="Basket preset (all, scenario_g, household, conservative)")
    p_plan.set_defaults(func=cmd_plan)

    # instructions
    p_inst = subparsers.add_parser("instructions", help="Generate buyer instructions")
    p_inst.add_argument("--store", choices=["cvs", "walgreens"], default="cvs", help="Target store")
    p_inst.add_argument("--format", choices=["md", "html"], default="md", help="Output format")
    p_inst.add_argument("--basket", type=str, default="all", help="Basket preset")
    p_inst.add_argument("--output-dir", type=str, default="output", help="Output destination folder")
    p_inst.set_defaults(func=cmd_instructions)

    # send-email
    p_email = subparsers.add_parser("send-email", help="Send instructions email")
    p_email.add_argument("--recipient", type=str, required=True, help="Recipient email address")
    p_email.add_argument("--store", choices=["cvs", "walgreens"], default="cvs", help="Target store")
    p_email.add_argument("--dry-run", action="store_true", help="Save locally without sending SMTP")
    p_email.set_defaults(func=cmd_send_email)

    # run-weekly
    p_run = subparsers.add_parser("run-weekly", help="Run complete weekly automation pipeline")
    p_run.add_argument("--store", choices=["cvs", "walgreens", "all"], default="all", help="Stores to process")
    p_run.add_argument("--recipient", type=str, default=None, help="Recipient email address")
    p_run.add_argument("--dry-run", action="store_true", help="Dry run mode (local export)")
    p_run.set_defaults(func=cmd_run_weekly)

    # serve (REST API server for Muse AI, frontend widgets, webhooks)
    p_serve = subparsers.add_parser("serve", help="Run HTTP/REST API server for Muse AI and webhooks")
    p_serve.add_argument("--host", type=str, default="0.0.0.0", help="Binding host")
    p_serve.add_argument("--port", type=int, default=8000, help="Port to listen on")
    p_serve.set_defaults(func=cmd_serve)

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
