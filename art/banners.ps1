# Draws the 1300x372 Nexus banners from source.png (the game's key art).
Add-Type -AssemblyName System.Drawing
$art = [System.Drawing.Image]::FromFile("$PSScriptRoot\source.png")

function New-Banner($file, $title, $line) {
    $bmp = [System.Drawing.Bitmap]::new(1300, 372)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.InterpolationMode = 'HighQualityBicubic'
    $g.TextRenderingHint = 'AntiAliasGridFit'
    # darkened backdrop from the blurred side of the art, portrait on the right
    $g.DrawImage($art, [System.Drawing.Rectangle]::new(0, 0, 1300, 372), 0, 90, 175, 50, 'Pixel')
    $g.FillRectangle([System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(190, 8, 6, 4)), 0, 0, 1300, 372)
    $g.DrawImage($art, [System.Drawing.Rectangle]::new(960, 0, 300, 372), 175, 0, 290, 360, 'Pixel')

    $gold = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(233, 196, 106))
    $g.DrawString($title, [System.Drawing.Font]::new('Georgia', 62, 'Bold', 'Pixel'), [System.Drawing.Brushes]::White, 55, 80)
    $g.DrawString($line, [System.Drawing.Font]::new('Georgia', 34, 'Bold', 'Pixel'), $gold, 60, 170)
    $g.DrawString('S.T.A.L.K.E.R.: Clear Sky - Enhanced Edition', [System.Drawing.Font]::new('Segoe UI', 26, 'Regular', 'Pixel'), [System.Drawing.Brushes]::White, 60, 248)

    $jpeg = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object MimeType -eq 'image/jpeg'
    $quality = [System.Drawing.Imaging.EncoderParameters]::new(1)
    $quality.Param[0] = [System.Drawing.Imaging.EncoderParameter]::new([System.Drawing.Imaging.Encoder]::Quality, 92L)
    $bmp.Save("$PSScriptRoot\$file", $jpeg, $quality)
    $g.Dispose(); $bmp.Dispose()
}

New-Banner 'faster-crouching-banner.jpg' 'Faster Crouching' 'Move twice as fast while crouched'
New-Banner 'no-exclusive-upgrades-banner.jpg' 'No Exclusive Upgrades' 'Both branches, at the normal price'
New-Banner 'faster-bolt-throw-banner.jpg' 'Faster Bolt Throw' 'Throw bolts four times faster'
New-Banner 'faster-pistol-draw-banner.jpg' 'Faster Pistol Draw' 'Switch to your pistol three times faster'
New-Banner 'unload-all-weapons-banner.jpg' 'Unload All Weapons' 'One click to empty every spare weapon'
New-Banner 'fix-pack-banner.jpg' "Doezer's CS Zone Kit" 'Bug fixes, crash fixes and optional tweaks'
New-Banner 'teleport-banner.jpg' 'Teleport' 'Click the map and you are there'
New-Banner 'camp-names-banner.jpg' 'Camp Names' 'Every camp named on your PDA map'
New-Banner 'forgiving-falls-banner.jpg' 'Forgiving Falls' 'Safer drops, dangerous heights'
$art.Dispose()
