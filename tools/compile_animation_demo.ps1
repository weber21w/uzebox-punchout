param(
    [string]$AvrBin = "$env:LOCALAPPDATA\Arduino15\packages\arduino\tools\avr-gcc\7.3.0-atmel3.6.1-arduino7\bin"
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$kernel = [IO.Path]::GetFullPath((Join-Path $root '..\..\kernel'))
$out = Join-Path $root 'build\animation-demo'
$cc = Join-Path $AvrBin 'avr-gcc.exe'
$flags = @('-mmcu=atmega644','-DF_CPU=28636360UL','-Os','-std=gnu99',
    '-fsigned-char','-ffunction-sections','-fdata-sections','-fno-toplevel-reorder',
    '-DVIDEO_MODE=1','-DTILE_WIDTH=8','-DINTRO_LOGO=0','-DNO_EEPROM_FORMAT=1','-DSOUND_MIXER=1',
    '-DENABLE_MIXER=1',"-I$kernel","-I$out")
$sources = @('uzeboxVideoEngineCore.s','uzeboxCore.c','uzeboxSoundEngineCore.s',
    'uzeboxSoundEngine.c','uzeboxVideoEngine.c') | ForEach-Object { Join-Path $kernel $_ }
$sources += Join-Path $root 'src\AnimationDemo.c'
$objects = @()
foreach ($source in $sources) {
    $object = Join-Path $out ([IO.Path]::GetFileNameWithoutExtension($source)+'.o')
    $language = if ($source.EndsWith('.s')) { 'assembler-with-cpp' } else { 'c' }
    & $cc @flags -x $language -c $source -o $object
    if ($LASTEXITCODE) { throw "Compile failed: $source" }
    $objects += $object
}
$elf = Join-Path $out 'PunchOutDemo.elf'
& $cc -mmcu=atmega644 '-Wl,--gc-sections' "-Wl,-Map=$out\PunchOutDemo.map" @objects -o $elf
if ($LASTEXITCODE) { throw 'Link failed' }
& (Join-Path $AvrBin 'avr-objcopy.exe') -O ihex -R .eeprom $elf (Join-Path $out 'PunchOutDemo.hex')
if ($LASTEXITCODE) { throw 'HEX export failed' }
& (Join-Path $AvrBin 'avr-objcopy.exe') -O binary -R .eeprom $elf (Join-Path $out 'PunchOutDemo.bin')
if ($LASTEXITCODE) { throw 'Binary export failed' }
& (Join-Path $AvrBin 'avr-size.exe') -C --mcu=atmega644 $elf
if ($LASTEXITCODE) { throw 'Size check failed' }
