"""Generate a small original fictional text-table PDF (no external packages)."""
from pathlib import Path
def make_pdf(path,lines):
    return make_pages(path,[lines])
def make_pages(path,pages):
    def esc(s):return s.replace("\\","\\\\").replace("(","\\(").replace(")","\\)")
    objects=[b"<< /Type /Catalog /Pages 2 0 R >>",b"",b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"]
    kids=[]
    for lines in pages:
        content="BT /F1 10 Tf 35 750 Td 15 TL\n"+"\n".join(f"({esc(line)}) Tj T*" for line in lines)+"\nET"
        body=content.encode("ascii")
        page_id=len(objects)+1;stream_id=page_id+1;kids.append(f"{page_id} 0 R")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {stream_id} 0 R >>".encode())
        objects.append(f"<< /Length {len(body)} >>\nstream\n".encode()+body+b"\nendstream")
    objects[1]=f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode()
    buf=bytearray(b"%PDF-1.4\n");offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(buf));buf.extend(f"{i} 0 obj\n".encode()+obj+b"\nendobj\n")
    xref=len(buf);buf.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    for pos in offsets[1:]:buf.extend(f"{pos:010d} 00000 n \n".encode())
    buf.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    Path(path).write_bytes(buf)
def example(path):
    row=lambda date,desc,debit,credit,ref,currency:f"{date:<13}{desc:<25}{debit:<12}{credit:<12}{ref:<14}{currency}"
    make_pdf(path,["FICTIONAL BANK STATEMENT - NOT A REAL ACCOUNT","For demonstration only",
        row("Date","Description","Debit","Credit","Reference","Currency"),
        row("2027-01-01","Fictional deposit","","100.00","PDF-001","NGN"),
        row("2027-01-02","Fictional purchase","12.34","","PDF-002","NGN"),
        row("2027-01-03","Fictional refund","","5.00","PDF-003","NGN"),"END OF FICTIONAL TABLE"])
if __name__=="__main__":
    example(Path(__file__).resolve().parents[1]/"examples"/"synthetic-statement.pdf")
