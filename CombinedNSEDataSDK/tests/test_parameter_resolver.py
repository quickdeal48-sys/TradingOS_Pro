from nsedatasdk.parameter_resolver import ParameterResolver


def test_parameter_defaults():

    resolver = ParameterResolver({})

    endpoint = {
        "parameters": [
            {
                "name": "symbol",
                "default": "NIFTY",
            },
            {
                "name": "series",
                "default": "EQ",
            },
        ]
    }

    params = resolver.resolve(endpoint)

    assert params == {
        "symbol": "NIFTY",
        "series": "EQ",
    }


def test_parameter_override():

    resolver = ParameterResolver({})

    endpoint = {
        "parameters": [
            {
                "name": "symbol",
                "default": "NIFTY",
            }
        ]
    }

    params = resolver.resolve(
        endpoint,
        {
            "symbol": "BANKNIFTY",
        },
    )

    assert params["symbol"] == "BANKNIFTY"

