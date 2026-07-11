from nsedatasdk import NSEDataSDK

sdk = NSEDataSDK()
status = sdk.market.status()
print(status.keys())
print(status.get("marketState", [None])[0])
