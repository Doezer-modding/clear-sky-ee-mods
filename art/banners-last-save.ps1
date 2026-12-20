# Draws the 1300x372 Nexus banners (same look as clear-sky-ee-mods): title left, a mock main menu with "Last save" on top, key-art cover right.
Add-Type -AssemblyName System.Drawing
# source-*.png: key art (cs: clear-sky-ee-mods/art/source.png; soc/cop: Vortex plugin gameart.png).

function New-Banner($file, $game, $key, $sx, $sw) {
    $art = [System.Drawing.Image]::FromFile("$PSScriptRoot\source-$key.png")
    $bmp = [System.Drawing.Bitmap]::new(1300, 372)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = 'AntiAlias'; $g.InterpolationMode = 'HighQualityBicubic'; $g.TextRenderingHint = 'AntiAliasGridFit'
    # backdrop: blurred edge strip of the art, darkened, then a left-to-right shade so the title stays readable
    $g.DrawImage($art, [System.Drawing.Rectangle]::new(0, 0, 1300, 372), 0, 90, 170, 50, 'Pixel')
    $g.FillRectangle([System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(205, 8, 6, 4)), 0, 0, 1300, 372)
    $sh = [System.Drawing.Drawing2D.LinearGradientBrush]::new([System.Drawing.Rectangle]::new(0,0,900,372), [System.Drawing.Color]::FromArgb(255,8,6,4), [System.Drawing.Color]::FromArgb(0,8,6,4), 0.0)
    $g.FillRectangle($sh, 0, 0, 900, 372)
    $gold = [System.Drawing.Color]::FromArgb(233, 196, 106)
    $goldB = [System.Drawing.SolidBrush]::new($gold)
    $g.DrawString('Last Save Main Menu', [System.Drawing.Font]::new('Georgia', 62, 'Bold', 'Pixel'), [System.Drawing.Brushes]::White, 55, 80)
    $g.DrawString('Continue from the main menu', [System.Drawing.Font]::new('Georgia', 34, 'Bold', 'Pixel'), $goldB, 60, 170)
    $g.DrawString($game, [System.Drawing.Font]::new('Segoe UI', 26, 'Regular', 'Pixel'), [System.Drawing.Brushes]::White, 60, 248)
    # mock menu
    $f = [System.Drawing.Font]::new('Segoe UI', 22, 'Regular', 'Pixel')
    $items = 'Last save', 'New game', 'Load game', 'Options', 'Quit'
    $x = 780; $y = 62
    for ($i = 0; $i -lt $items.Count; $i++) {
        $r = [System.Drawing.Rectangle]::new($x, $y + $i * 50, 210, 40)
        if ($i -eq 0) {
            $g.FillRectangle([System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(70, $gold)), $r)
            $g.DrawRectangle([System.Drawing.Pen]::new($gold, 2), $r)
            $g.DrawString($items[$i], $f, $goldB, $x + 16, $y + 6)
        } else {
            $g.DrawString($items[$i], $f, [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(140, 255, 255, 255)), $x + 16, $y + $i * 50 + 6)
        }
    }
    $cw = [int]($sw * 372 / 360)
    $g.DrawImage($art, [System.Drawing.Rectangle]::new(1300 - $cw, 0, $cw, 372), $sx, 0, $sw, 360, 'Pixel')
    $art.Dispose()
    $jpeg = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object MimeType -eq 'image/jpeg'
    $q = [System.Drawing.Imaging.EncoderParameters]::new(1)
    $q.Param[0] = [System.Drawing.Imaging.EncoderParameter]::new([System.Drawing.Imaging.Encoder]::Quality, 92L)
    $bmp.Save("$PSScriptRoot\$file", $jpeg, $q)
    $g.Dispose(); $bmp.Dispose()
}

New-Banner 'last-save-main-menu-cs-banner.jpg' 'S.T.A.L.K.E.R.: Clear Sky - Enhanced Edition' cs 175 290
New-Banner 'last-save-main-menu-soc-banner.jpg' 'S.T.A.L.K.E.R.: Shadow of Chornobyl - Enhanced Edition' soc 192 256
New-Banner 'last-save-main-menu-cop-banner.jpg' 'S.T.A.L.K.E.R.: Call of Prypiat - Enhanced Edition' cop 192 256
