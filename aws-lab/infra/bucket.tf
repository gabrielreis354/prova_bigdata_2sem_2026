# O recurso aws_s3_bucket é bloqueado por SCP no Learner Lab: o bucket é criado
# por uma stack CloudFormation gerenciada pelo Terraform (veja ../nuvem.md).
resource "aws_cloudformation_stack" "bucket" {
  name = "${var.bucket_name}-stack"

  template_body = jsonencode({
    Resources = {
      Dados = {
        Type = "AWS::S3::Bucket"
        Properties = {
          BucketName = var.bucket_name
          PublicAccessBlockConfiguration = {
            BlockPublicAcls       = true
            BlockPublicPolicy     = true
            IgnorePublicAcls      = true
            RestrictPublicBuckets = true
          }
          BucketEncryption = {
            ServerSideEncryptionConfiguration = [
              { ServerSideEncryptionByDefault = { SSEAlgorithm = "AES256" } }
            ]
          }
        }
      }
    }
    Outputs = {
      BucketName = { Value = { Ref = "Dados" } }
    }
  })
}

# O CloudFormation não remove bucket com objetos: no destroy, esvazia antes.
# Depende da stack, então é destruído antes dela. Exige a AWS CLI.
resource "terraform_data" "esvaziar_bucket" {
  input = aws_cloudformation_stack.bucket.outputs["BucketName"]

  provisioner "local-exec" {
    when    = destroy
    command = "aws s3 rm \"s3://${self.output}\" --recursive --region us-east-1"
  }
}
