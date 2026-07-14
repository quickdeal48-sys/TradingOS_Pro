from nsedatasdk.loaders.market_status import MarketStatusLoader


def test_market_status_loader_can_load():

    loader = MarketStatusLoader()

    assert loader.can_load("/api/marketStatus")

    assert not loader.can_load("/api/option-chain-v3")

