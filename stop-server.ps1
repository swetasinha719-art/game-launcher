# Stop the server job
$jobs = Get-Job | Where-Object { $_.Command -like "*python server.py*" }

if ($jobs) {
    foreach ($job in $jobs) {
        Write-Host "Stopping job ID: $($job.Id)"
        Stop-Job -Id $job.Id
        Remove-Job -Id $job.Id
    }
    Write-Host "Server job(s) stopped successfully"
} else {
    Write-Host "No server jobs found running"
}