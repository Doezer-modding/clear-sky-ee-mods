param([ValidateSet('cs', 'soc', 'cop')][string]$Game = 'cs')
$ErrorActionPreference = 'Stop'
$names = @{
    cs  = 'Clear Sky', 'runtime-weight-limits-banner.jpg'
    soc = 'Shadow of Chornobyl', 'runtime-weight-limits-soc-banner.jpg'
    cop = 'Call of Prypiat', 'runtime-weight-limits-cop-banner.jpg'
}
$gameName, $file = $names[$Game]
Add-Type -AssemblyName System.Drawing
$bitmap = [System.Drawing.Bitmap]::new(1300, 372)
$g = [System.Drawing.Graphics]::FromImage($bitmap)
$gold = [System.Drawing.Color]::FromArgb(233, 196, 106)
$goldBrush = [System.Drawing.SolidBrush]::new($gold)
$pen = [System.Drawing.Pen]::new($gold, 6)
$gradient = [System.Drawing.Drawing2D.LinearGradientBrush]::new(
    [System.Drawing.Rectangle]::new(0, 0, 1300, 372),
    [System.Drawing.Color]::FromArgb(15, 19, 20), [System.Drawing.Color]::FromArgb(47, 60, 53), 20.0)
$title = [System.Drawing.Font]::new('Georgia', 62, 'Bold', 'Pixel')
$subtitle = [System.Drawing.Font]::new('Segoe UI', 34, 'Regular', 'Pixel')
$gameFont = [System.Drawing.Font]::new('Segoe UI', 25, 'Regular', 'Pixel')
try {
    $g.SmoothingMode = 'AntiAlias'
    $g.TextRenderingHint = 'AntiAliasGridFit'
    $g.FillRectangle($gradient, 0, 0, 1300, 372)
    $g.FillRectangle($goldBrush, 52, 77, 6, 215)
    $g.DrawString('Runtime Weight Limits', $title, [System.Drawing.Brushes]::White, 76, 80)
    $g.DrawString('Set your carry limit in-game', $subtitle, $goldBrush, 80, 177)
    $g.DrawString("S.T.A.L.K.E.R.: $gameName - Enhanced Edition", $gameFont, [System.Drawing.Brushes]::White, 80, 257)
    $g.DrawEllipse($pen, 961, 61, 250, 250)
    $g.DrawRectangle($pen, 1026, 134, 120, 111)
    $g.DrawRectangle($pen, 1052, 198, 68, 32)
    $g.DrawArc($pen, 1069, 111, 34, 31, 180, 180)
    $g.DrawLine($pen, 1045, 159, 1127, 159)
    $bitmap.Save((Join-Path $PSScriptRoot $file), [System.Drawing.Imaging.ImageFormat]::Jpeg)
} finally {
    foreach ($item in @($gameFont, $subtitle, $title, $gradient, $pen, $goldBrush, $g, $bitmap)) {
        $item.Dispose()
    }
}
