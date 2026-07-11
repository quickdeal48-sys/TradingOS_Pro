from nsedatasdk import NSEDataSDK


def test_sdk_constructs():
    sdk = NSEDataSDK()
    assert sdk.market is not None
    assert sdk.options is not None
    assert sdk.historical is not None
    assert sdk.reports is not None
