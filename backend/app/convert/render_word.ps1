# Chuyển các tệp .docx trong một thư mục thành .pdf bằng Microsoft Word (COM). Chỉ dùng cho BỘ ĐO (docs/18 mục 11.3):
# so vị trí chữ trên bản Word dựng ra với bản gốc. Không dùng trong luồng chạy thật của tool.
#   powershell -File render_word.ps1 -Dir D:\Project\AI\data\eval\nd30-out\path1-e2 [-Only 03-cv]
# Mỗi tệp một phiên Word riêng: tệp làm Word sập (docx sai cấu trúc) chỉ hỏng tệp đó, và được báo "LOI".
param([Parameter(Mandatory = $true)][string]$Dir, [string]$Only = "")
Get-ChildItem -Path $Dir -Filter *.docx | Where-Object { $Only -eq "" -or $_.BaseName -like "*$Only*" } | ForEach-Object {
    $pdf = [System.IO.Path]::ChangeExtension($_.FullName, ".pdf")
    if (Test-Path $pdf) { Remove-Item $pdf -Force }
    $word = $null
    try {
        $word = New-Object -ComObject Word.Application
        $word.Visible = $false
        $word.DisplayAlerts = 0
        $doc = $word.Documents.Open($_.FullName, $false, $true)
        $doc.SaveAs([ref]$pdf, [ref]17)   # 17 = wdFormatPDF
        $doc.Close([ref]0)
        Write-Output "OK $($_.Name)"
    } catch {
        Write-Output "LOI $($_.Name): $($_.Exception.Message)"
    } finally {
        if ($word) { try { $word.Quit() } catch { } }
        [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
    }
}
