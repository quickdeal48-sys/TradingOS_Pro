from downloader import NSEDownloader

api = NSEDownloader()

data = api.json("/api/marketStatus")

print(type(data))
print(data.keys())

