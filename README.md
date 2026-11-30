# Serverless Data Processing Pipeline on AWS
 
**Graded Assignment | Cloud and DevOps Foundations | M.Sc. Data Science and AI (Digital), BITS Pilani**
 
An event-driven, serverless data ingestion pipeline on AWS. Whenever a CSV file is uploaded to Amazon S3, an AWS Lambda function runs automatically, calculates file-level metrics (file type, size in bytes, row count, column count and processing timestamp), writes them to Amazon CloudWatch Logs, and stores them as an item in an Amazon DynamoDB table. Access is controlled with AWS IAM, and every step after the account set-up was done with a non-root IAM user.
 
---
 
## Table of Contents
 
- [About the Assignment](#about-the-assignment)
- [Architecture](#architecture)
- [AWS Resources](#aws-resources)
- [Security and Least Privilege](#security-and-least-privilege)
- [How the Pipeline Works](#how-the-pipeline-works)
- [Results and Validation](#results-and-validation)
- [Problems Faced and Solutions](#problems-faced-and-solutions)
- [Limitations and Hardening](#limitations-and-hardening)
- [Repository Structure](#repository-structure)
- [How to Reproduce](#how-to-reproduce)
- [Screenshots](#screenshots)
- [Cleanup](#cleanup)
- [Author](#author)
---
 
## About the Assignment
 
This project is a graded assignment for the **Cloud and DevOps Foundations** course of the M.Sc. Data Science and AI programme at BITS Pilani (Digital). The task is to build and document a serverless data processing pipeline using S3, Lambda, DynamoDB, CloudWatch and IAM, covering:
 
- **Part A:** IAM setup and security
- **Part B:** architecture design
- **Part C:** AWS resource setup
- **Part D:** output validation
followed by the problems faced and a reflection. The full write-up is in the [`report/`](report/AWS_Serverless_Pipeline_Report.pdf) folder.
 
## Architecture
 
![Architecture](architecture/serverless_data_pipeline_architecture.png)
 
1. A data analyst (IAM user `Assignment`) uploads a CSV file to the S3 bucket.
2. S3 raises an `ObjectCreated` event notification that invokes the Lambda function.
3. Lambda reads the bucket, key and size from the event and downloads the file with `GetObject` to count rows and columns.
4. The function prints a JSON metrics record, which Lambda ships to CloudWatch Logs.
5. The same record is written to the DynamoDB table with `PutItem`, keyed by `file_name`.
**Why event-driven:** processing starts the moment data arrives, with no server to run, patch or poll. Cost is pay-per-use (invocations were billed between 766 ms and 1,078 ms at 128 MB), Lambda scales with the number of uploads, and the uploader is decoupled from the processor.
 
## AWS Resources
 
| Resource | Name / configuration |
|---|---|
| Region | `ap-south-1` (Asia Pacific, Mumbai) |
| IAM user | `Assignment` (console access, no groups, no permissions boundary) |
| IAM user policy | `assignment-policy` (customer-managed, attached directly) |
| S3 bucket | `cs-p-assignment-bucket` |
| Lambda function | `assignment-lambada-fun` (Python, 128 MB) |
| Lambda execution role | `assignment-lambda-role` |
| Role policies | `AWSLambdaBasicExecutionRole` (AWS-managed) + inline `AssignmentLambdaS3DynamoDBAccess` |
| DynamoDB table | `FileProcessingMetadata` (partition key `file_name` (String), no sort key, on-demand capacity) |
| CloudWatch log group | `/aws/lambda/assignment-lambada-fun` |
 
> The function name contains the spelling `lambada` exactly as it was created in AWS and as it appears in the IAM policy and log group.
 
**Datasets used for testing**
 
| File | Size |
|---|---|
| `Europe_Sales_Records.csv` | 147.0 KB (150,516 B) |
| `traffic-source-1-2018.csv` | 114.0 KB (116,767 B) |
| `traffic-source-3-2018.csv` | 1.9 MB (2,006,498 B) |
 
## Security and Least Privilege
 
- **Separate identities.** A human identity (`Assignment`) is separated from the workload identity (`assignment-lambda-role`). The function never uses the user's credentials, and no access keys are stored in the code.
- **No administrator rights.** The user's policy lists only the five services the pipeline needs. Wildcard resources are used only for `List` and `Describe` actions, which cannot be limited to one resource.
- **Scoped changes.** Every action that changes something is limited to a named resource. The IAM actions that could allow privilege escalation are limited to the single role `assignment-lambda-role`, and `PassRole` is restricted to `lambda.amazonaws.com`.
- **Minimal execution role.** The Lambda role is trusted only by the Lambda service. Besides the basic CloudWatch logging permissions, it allows only `s3:GetObject` on the bucket's objects and `dynamodb:PutItem` on the one table.
| Service | Scope of `assignment-policy` | Purpose |
|---|---|---|
| S3 | Bucket and object actions on `cs-p-assignment-bucket` only | Create the bucket, upload CSVs, configure notification and bucket security |
| Lambda | Actions on the one function only | Create, deploy, trigger and test |
| DynamoDB | Actions on `FileProcessingMetadata` only | Create the table and verify items |
| IAM | Actions on `assignment-lambda-role` only; `PassRole` only to Lambda | Create the execution role |
| CloudWatch Logs | Read actions on the function's log group | Read the processing metrics |
 
## How the Pipeline Works
 
The Lambda function (baseline script, used as provided):
 
1. extracts the bucket, key and size from the S3 event
2. rejects anything that is not a `.csv` file with a `400` response
3. reads the file with Python's `csv` module (rows = lines minus the header, columns = header length)
4. prints the metrics as JSON to CloudWatch
5. calls `put_item` on `FileProcessingMetadata`
Before real uploads, a saved test event (`S3_CSV_Test`, see [`lambda/test-event.json`](lambda/s3-csv_test.json)) confirmed that the function returned status 200. The three CSVs were then uploaded one at a time, each firing the trigger separately.
 
## Results and Validation
 
| File | Size (bytes) | Rows | Cols | processed_at (UTC) | Duration | Billed | Max memory |
|---|---|---|---|---|---|---|---|
| `traffic-source-3-2018.csv` | 2,006,498 | 26,598 | 6 | 2026-11-27 09:17:03 | 1077.96 ms | 1078 ms | 114 MB |
| `traffic-source-1-2018.csv` | 116,767 | 1,563 | 6 | 2026-11-27 09:12:19 | 442.01 ms | 766 ms | 101 MB |
| `Europe_Sales_Records.csv` | 150,516 | 1,330 | 14 | 2026-11-27 09:0x (test run: 08:50:25) | 483.09 ms (test) | 806 ms (test) | 101 MB |
 
- **The trigger works.** Each `processed_at` value equals the S3 upload time to the second (14:47:03 IST is 09:17:03 UTC, and 14:42:19 IST is 09:12:19 UTC), so the uploads started the invocations.
- **The data is consistent end to end.** DynamoDB sizes match S3, and row and column counts match between the log and the table. A full table scan returned three items for three uploads.
- **Test run size.** The test run showed size 250 only because the test event carries a placeholder value.
## Problems Faced and Solutions
 
| # | Problem | Cause | Solution |
|---|---|---|---|
| 1 | Creating the Lambda role stopped with "Access denied to `iam:ListPolicies`" | `assignment-policy` had no IAM discovery actions | Added a read-only statement (`ListPolicies`, `GetPolicy`, `GetPolicyVersion`); the role was then created |
| 2 | A test run ended in `AccessDenied` on `s3:PutObject` | An extra `upload_report` step tried to write to S3, but the role is read-only on S3 | No write permission was granted; the function keeps the baseline behaviour. Writing into the trigger bucket could also re-invoke the function |
| 3 | Function page showed Triggers (0) | The S3 event notification had not yet been attached | Tested with the saved event first, then added the S3 trigger and proved it with real uploads |
| 4 | IAM console flagged "Enabled without MFA" | Console access was enabled with a password only | Accepted for a short-lived assignment account; listed as a hardening step |
 
## Limitations and Hardening
 
**Limitations**
 
- **Memory scaling:** the script reads the whole file into memory. The 1.9 MB file already used 114 MB of the 128 MB configured, so much larger files would fail. The fix is more memory or streaming the file.
- **Overwrite on re-upload:** the partition key is `file_name` alone, so uploading the same name again overwrites the earlier record. A composite key with `processed_at` as sort key would keep history.
- **Set-up permissions remain:** the user can still change the role, function and bucket notification, and MFA is off.
**How I would harden it:** remove the set-up permissions after the build, enable MFA, add S3 encryption and versioning, set log retention, and add a CloudWatch error alarm with a dead-letter queue.
 
## Repository Structure
 
```
.
├── architecture/
│   └── architecture.png            # Architecture diagram
├── lambda/
│   ├── lambda_function.py          # Deployed Lambda function code
│   └── test-event.json             # Sample S3 event (S3_CSV_Test)
├── iam/
│   ├── assignment-policy.json      # IAM user policy
│   └── lambda-inline-policy.json   # AssignmentLambdaS3DynamoDBAccess
├── screenshots/                    # Evidence images
├── sample-data/                    # Small sample CSV(s) only
├── report/
│   └── AWS_Serverless_Pipeline_Report.pdf
└── README.md
```
 
## How to Reproduce
 
1. **IAM:** create a non-root IAM user with a least-privilege policy, then create the Lambda execution role (`AWSLambdaBasicExecutionRole` plus an inline policy allowing `s3:GetObject` on the bucket and `dynamodb:PutItem` on the table).
2. **S3:** create the bucket in `ap-south-1`.
3. **DynamoDB:** create the table with partition key `file_name` (String) and on-demand capacity.
4. **Lambda:** create the function (Python, 128 MB) with the code in `lambda/lambda_function.py` and the execution role.
5. **Test:** run the saved test event (`lambda/test-event.json`) and confirm status 200.
6. **Trigger:** add an S3 `ObjectCreated` trigger on the bucket.
7. **Validate:** upload a CSV and check the CloudWatch log group and a scan of the DynamoDB table.
## Screenshots
 
All evidence images are in the [`screenshots/`](screenshots/) folder.
 
### Key screenshots
 
| Screenshot | What it shows |
|---|---|
| ![IAM user](screenshots/IAM-user.png) | IAM user `Assignment` with `assignment-policy` attached |
| ![Trigger](screenshots/trigger.png) | S3 added as a trigger of the Lambda function |
| ![Event log](screenshots/event_log.png) | CloudWatch log events with the processed file metrics |
 
### Errors encountered
 
| Screenshot | Problem |
|---|---|
| ![E1](screenshots/E1-lambad-role.png) | **E1:** access denied to `iam:ListPolicies` while creating the Lambda role |
| ![E2](screenshots/E2-lamnbda-ececution.png) | **E2:** `AccessDenied` for `s3:PutObject` in the CloudWatch log |
| ![E3](screenshots/E3-trigger-event.png) | **E3:** Triggers (0) before the S3 trigger was attached |
 
### Step-by-step evidence
 
![Screenshot 01-1](screenshots/01-1.png)
 
![Screenshot 01-2](screenshots/01-2.png)
 
![Screenshot 02-1](screenshots/02-1.png)
 
![Screenshot 02-2](screenshots/02-2.png)
 
![Screenshot 02-3](screenshots/02-3.png)
 
![Screenshot 02-4](screenshots/02-4.png)
 
![Screenshot 02-5](screenshots/02-5.png)
 
![Screenshot 02-6](screenshots/02-6.png)
 
![Screenshot 02-7](screenshots/02-7.png)
 
![Screenshot 02-8](screenshots/02-8.png)
 
![Screenshot 02-9](screenshots/02-9.png)
 
![Screenshot 02-10](screenshots/02-10.png)
 
![Screenshot 02-11](screenshots/02-11.png)
 
![Screenshot 02-12](screenshots/02-12.png)
 
![Screenshot 02-13](screenshots/02-13.png)
 
![Screenshot 02-14](screenshots/02-14.png)
 
![Screenshot 02-15](screenshots/02-15.png)
 
![Screenshot 02-16](screenshots/02-16.png)
 
![Screenshot 02-17](screenshots/02-17.png)
 
## Cleanup
 
To avoid charges after grading, delete the Lambda function, the DynamoDB table, the S3 bucket contents and the bucket, then the IAM role, policies and user.
 
## Author
 
**Vikas Malakar**
M.Sc. Data Science and AI, BITS Pilani (Digital)
GitHub: [Vikas-malakar0281](https://github.com/Vikas-malakar0281)
 
