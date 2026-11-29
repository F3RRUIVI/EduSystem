from io import BytesIO
from openpyxl import Workbook, load_workbook
from reports import sheet

def test_report_literal_strings():
    wb=Workbook();ws=sheet(wb,'Test',['Name','Attendance'],[['=1+1',75]],perc=(2,))
    f=BytesIO();wb.save(f);f.seek(0);ws=load_workbook(f)['Test']
    assert ws['A2'].data_type=='s' and ws['A2'].value=='=1+1'
    assert ws['B2'].value==0.75 and ws.freeze_panes=='A2'
