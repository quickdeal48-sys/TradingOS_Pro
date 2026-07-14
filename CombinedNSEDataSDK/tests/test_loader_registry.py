from nsedatasdk.loaders.registry import LoaderRegistry
from nsedatasdk.loaders.market_status import MarketStatusLoader


def test_market_status_loader_registration():

    registry = LoaderRegistry()

    loader = MarketStatusLoader()

    registry.register(loader)

    found = registry.find("/api/marketStatus")

    assert found is loader

