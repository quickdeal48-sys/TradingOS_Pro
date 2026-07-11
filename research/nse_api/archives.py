from downloader import NSEDownloader


class NSEArchives:

    def __init__(self):
        self.api = NSEDownloader()

    def reports(self, archives, date):
        return self.api.json(
            "/api/reports",
            params={
                "archives": archives,
                "date": date,
                "type": "Archives"
            }
        )

