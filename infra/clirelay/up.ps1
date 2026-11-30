# Chạy CliRelay (gateway.tranduyai.id.vn) từ bất kỳ thư mục nào.
# Dùng: .\up.ps1            -> docker compose up -d
#       .\up.ps1 logs -f cli-proxy-api
#       .\up.ps1 down
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$ComposeArgs)

$here = $PSScriptRoot
$proj = Resolve-Path (Join-Path $here '..\..\clirelay')
if (-not $ComposeArgs) { $ComposeArgs = @('up', '-d') }

# Compose của upstream dùng ${PWD} làm thư mục dự án (nơi ghi .env, config.yaml, postgres-data...).
# PWD kế thừa từ shell gọi script nên có thể là thư mục khác (đã từng ghi nhầm ra gốc repo) -> đặt rõ ràng.
$env:PWD = $proj.Path
$env:CLIRELAY_PROJECT_DIR = $proj.Path
$env:CLIRELAY_EDGE_CONF = Join-Path $here 'nginx.conf'

docker compose --project-directory $proj `
    -f (Join-Path $proj 'docker-compose.yml') `
    -f (Join-Path $here 'docker-compose.override.yml') `
    @ComposeArgs
