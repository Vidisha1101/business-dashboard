import urllib.request
from pathlib import Path

base = Path(r'C:\Users\kisho\OneDrive\Desktop\office\backend')
(base / 'sample_stock.csv').write_text('Product Name,Stock,Date,Current Stock,Purchase Price\nWidget,10,2026-05-01,8,45\n', encoding='utf-8')
(base / 'sample_bill.csv').write_text('Date,Customer Name,Product Name,Qty Sold,Selling Price,Amount Received,Payment Status\n2026-05-01,Acme,Widget,2,50,100,Paid\n', encoding='utf-8')


def post(path, fname):
    boundary = '----WebKitFormBoundary7MA4YWxkTrZu0gW'
    body = (
        b'--' + boundary.encode() + b'\r\n'
        b'Content-Disposition: form-data; name="file"; filename="' + fname.encode() + b'"\r\n'
        b'Content-Type: text/csv\r\n\r\n' + (base / fname).read_bytes() + b'\r\n'
        b'--' + boundary.encode() + b'--\r\n'
    )
    req = urllib.request.Request('http://127.0.0.1:8010' + path, data=body, headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
    with urllib.request.urlopen(req) as response:
        print(path, response.status, response.read().decode())


post('/upload/stock', 'sample_stock.csv')
post('/upload/bill', 'sample_bill.csv')
