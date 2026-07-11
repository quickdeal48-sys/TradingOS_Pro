from nsedatasdk import NSEDataSDK

sdk = NSEDataSDK()
checks = {
    "market_status": lambda: sdk.market.status(),
    "master_quote": lambda: sdk.market.master_quote(),
    "most_active_underlying": lambda: sdk.analysis.most_active_underlying(),
    "snapshot_contracts": lambda: sdk.snapshots.derivatives("contracts", 20),
    "option_contract_info": lambda: sdk.options.contract_info("NIFTY"),
}
for name, fn in checks.items():
    try:
        result = fn()
        print(name, "OK", type(result).__name__)
    except Exception as exc:
        print(name, "FAILED", exc)
