$job = Start-Job -ScriptBlock {
    Set-Location "C:\game-launcher"
    python server.py
}

# Display job information
Write-Host "Server job started with ID: $($job.Id)"
Write-Host "Job State: $($job.State)"
Write-Host ""
Write-Host "To check job status: Get-Job -Id $($job.Id)"
Write-Host "To view job output: Receive-Job -Id $($job.Id)"
Write-Host "To stop the job: Stop-Job -Id $($job.Id); Remove-Job -Id $($job.Id)"
Write-Host ""
Write-Host "Job is running in background. Server should be accessible at http://localhost:5000"