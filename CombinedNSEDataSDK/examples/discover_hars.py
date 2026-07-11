from nsedatasdk.discovery import EndpointDiscoveryEngine

# Change these paths to your HAR files or ZIP folders.
inputs = [
    "E:/HAR 107 7AM last ++/www.nseindia.com.har",
    "E:/HAR Last",
    "E:/www.nseindia.com.har",
]

engine = EndpointDiscoveryEngine()
summary = engine.scan(inputs)
paths = engine.write_outputs(summary, "endpoint_discovery")

print("Unique endpoints:", len(summary.endpoints))
for name, path in paths.items():
    print(name, path)
