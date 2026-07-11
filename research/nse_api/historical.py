from downloader import NSEDownloader


class NSEHistorical:

    def __init__(self):
        self.api = NSEDownloader()

    def fo_cpv(self, **params):
        """
        Generic wrapper around NSE FO CPV endpoint.

        Example:

        fo_cpv(
            from="08-04-2026",
            to="08-07-2026",
            instrumentType="OPTSTK",
            symbol="ABB",
            year="2026",
            expiryDate="25-AUG-2026",
            optionType="CE"
        )
        """

        return self.api.json(
            "/api/historicalOR/foCPV",
            params=params
        )

