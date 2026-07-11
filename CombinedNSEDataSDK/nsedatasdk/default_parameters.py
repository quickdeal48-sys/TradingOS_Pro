"""
Default parameter values for NSE endpoints.

The ParameterResolver uses these when the caller
does not explicitly provide a required parameter.
"""

DEFAULT_PARAMETERS = {

    "/api/option-chain-v3": {
        "symbol": "NIFTY",
    },

    "/api/option-chain-currency": {
        "symbol": "USDINR",
    },

    "/api/noncompbid-issue": {
        "index": "activeissues",
    },

    "/api/daily-reports": {
        "key": "CM",
    },

    "/api/merged-daily-reports": {
        "key": "CM",
    },

    "/api/liveInterest-rate-future": {
        "index": "NIFTY",
    },

    "/api/refrates": {
        "index": "currencyspotrates",
    },

    "/api/market-data-pre-open-fno": {
        "key": "FUTIDX",
    },


}

