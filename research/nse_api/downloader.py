from session import NSESession


class NSEDownloader:

    def __init__(self):
        self.client = NSESession()

    def json(self, endpoint, params=None):
        r = self.client.get(endpoint, params=params)
        return r.json()

    def text(self, endpoint, params=None):
        r = self.client.get(endpoint, params=params)
        return r.text

    def bytes(self, endpoint, params=None):
        r = self.client.get(endpoint, params=params)
        return r.content

