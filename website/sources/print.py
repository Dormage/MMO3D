from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import mm
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from io import BytesIO
buf=BytesIO()
w,h=303*mm,426*mm
c=Canvas(buf,pagesize=(w,h))
c.drawImage('layers/a3.png',0,0,width=w,height=h)
c.showPage()
c.save()
p=PdfReader(buf).pages[0]
p.trimbox=RectangleObject([3*mm,3*mm,300*mm,423*mm])
p.bleedbox=RectangleObject([0,0,w,h])
out=PdfWriter()
out.add_page(p)
out.add_metadata({'/Title':'MMOBPG | Campus poster'})
out.write('../assets/poster-a3.pdf')
