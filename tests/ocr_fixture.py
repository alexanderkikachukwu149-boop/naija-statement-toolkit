"""Generate a fictional scan with image pixels only, no hidden text layer."""
from pathlib import Path
import zlib
from ocr_pdf import isolated,read_pgm,MAX_PIXELS
ROOT=Path(__file__).resolve().parents[1]
def make_scan(dest,source=ROOT/"examples/synthetic-statement.pdf"):
    raster=isolated(['/usr/bin/pdftoppm','-f','1','-l','1','-singlefile','-gray','-scale-to',str(MAX_PIXELS),'-'],source.read_bytes(),MAX_PIXELS**2+128,25)
    w,h,pixels=read_pgm(raster);image=zlib.compress(pixels)
    content=b'q 612 0 0 792 0 0 cm /Im0 Do Q'
    objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
      b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>',
      f'<< /Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode /Length {len(image)} >>\nstream\n'.encode()+image+b'\nendstream',
      f'<< /Length {len(content)} >>\nstream\n'.encode()+content+b'\nendstream']
    buf=bytearray(b'%PDF-1.4\n');offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(buf));buf.extend(f'{i} 0 obj\n'.encode()+obj+b'\nendobj\n')
    xref=len(buf);buf.extend(b'xref\n0 6\n0000000000 65535 f \n')
    for offset in offsets[1:]:buf.extend(f'{offset:010d} 00000 n \n'.encode())
    buf.extend(f'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    Path(dest).write_bytes(buf)
if __name__=='__main__':make_scan(ROOT/"examples/synthetic-scanned.pdf")
