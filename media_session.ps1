$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
Add-Type -AssemblyName System.Drawing

$sessionType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,Windows.Media.Control,ContentType=WindowsRuntime]
$propertiesType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties,Windows.Media.Control,ContentType=WindowsRuntime]
$streamType = [Windows.Storage.Streams.IRandomAccessStreamWithContentType,Windows.Storage.Streams,ContentType=WindowsRuntime]
$randomAccessType = [Windows.Storage.Streams.IRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
$asStream = [System.IO.WindowsRuntimeStreamExtensions].GetMethod('AsStream', [Type[]]@($randomAccessType))
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
    $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1

function Wait-WinRt($operation, [Type]$resultType) {
    $task = $asTask.MakeGenericMethod($resultType).Invoke($null, @($operation))
    if (!$task.Wait(3500)) { throw 'Windows media session timed out.' }
    $task.Result
}

function Convert-Artwork($thumbnail) {
    if ($null -eq $thumbnail) { return '' }
    $nativeStream = Wait-WinRt ($thumbnail.OpenReadAsync()) $streamType
    $stream = $asStream.Invoke($null, @($nativeStream))
    try {
        $image = [System.Drawing.Image]::FromStream($stream)
        try {
            $size = 96
            $square = [Math]::Min($image.Width, $image.Height)
            $bitmap = New-Object Drawing.Bitmap($size, $size)
            try {
                $graphics = [Drawing.Graphics]::FromImage($bitmap)
                try {
                    $graphics.Clear([Drawing.Color]::Black)
                    $graphics.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
                    $destination = New-Object Drawing.Rectangle(0, 0, $size, $size)
                    $left = [int](($image.Width - $square) / 2)
                    $top = [int](($image.Height - $square) / 2)
                    $graphics.DrawImage($image, $destination, $left, $top, $square, $square, [Drawing.GraphicsUnit]::Pixel)
                } finally { $graphics.Dispose() }
                $pixels = New-Object 'byte[]' ($size * $size * 2)
                for ($y = 0; $y -lt $size; $y++) {
                    for ($x = 0; $x -lt $size; $x++) {
                        $pixel = $bitmap.GetPixel($x, $y)
                        $word = (([int]$pixel.R -band 248) -shl 8) -bor (([int]$pixel.G -band 252) -shl 3) -bor ([int]$pixel.B -shr 3)
                        $offset = 2 * ($y * $size + $x)
                        $pixels[$offset] = [byte]($word -shr 8)
                        $pixels[$offset+1] = [byte]($word -band 255)
                    }
                }
                [Convert]::ToBase64String($pixels)
            } finally { $bitmap.Dispose() }
        } finally { $image.Dispose() }
    } finally {
        $stream.Dispose()
    }
}

$manager = Wait-WinRt ($sessionType::RequestAsync()) $sessionType
$previous = ''
while ($true) {
    $session = $manager.GetCurrentSession()
    $record = @{ title = ''; key = ''; playing = $false; elapsed = $null; duration = $null }
    if ($session) {
        try {
            $properties = Wait-WinRt ($session.TryGetMediaPropertiesAsync()) $propertiesType
            if ($properties.Title) {
                $record.title = $properties.Title
                $record.key = ConvertTo-Json -Compress -InputObject @($session.SourceAppUserModelId,$properties.Title,$properties.Artist,$properties.AlbumTitle)
                $record.playing = $session.GetPlaybackInfo().PlaybackStatus.ToString() -eq 'Playing'
                $timeline = $session.GetTimelineProperties()
                $duration = ($timeline.EndTime - $timeline.StartTime).TotalSeconds
                if ($duration -gt 0) {
                    $position = ($timeline.Position - $timeline.StartTime).TotalSeconds
                    $age = ([DateTimeOffset]::UtcNow - $timeline.LastUpdatedTime).TotalSeconds
                    if ($record.playing -and $age -ge 0 -and $age -lt $duration) { $position += $age }
                    $record.duration = $duration
                    $record.elapsed = [Math]::Max(0, [Math]::Min($position, $duration))
                }
                if ($record.key -ne $previous) {
                    try { $record.art = Convert-Artwork $properties.Thumbnail }
                    catch {
                        [Console]::Error.WriteLine($_.Exception.GetBaseException().Message)
                        $record.art = ''
                    }
                }
            }
        } catch {
            $record = @{ title = ''; key = ''; playing = $false; elapsed = $null; duration = $null }
        }
    }
    $previous = $record.key
    [Console]::WriteLine((ConvertTo-Json -InputObject $record -Compress -Depth 4))
    Start-Sleep -Milliseconds 850
}
