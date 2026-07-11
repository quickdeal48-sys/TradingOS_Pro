from pathlib import Path
from nsedatasdk.intelligence import load_intelligence

path = Path(__file__).resolve().parents[1] / "docs" / "endpoint_intelligence" / "endpoint_intelligence.json"
report = load_intelligence(path)
print("Endpoints:", report.summary["endpoint_count"])
print("Stable:", report.summary["stable"])
print("Generally stable:", report.summary["generally_stable"])
print("Experimental:", report.summary["experimental"])
print("\nTop endpoints by stability:")
for endpoint in sorted(report.endpoints, key=lambda x: x.stability_score, reverse=True)[:10]:
    print(f"{endpoint.stability_score:5.1f}  {endpoint.path}  cache={endpoint.cache_ttl_seconds}s")
