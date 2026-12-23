# The latest Amazon Linux 2023 image, published by AWS.
data "aws_ssm_parameter" "amazon_linux" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

# The role gives the server temporary permissions, so no access key is stored
# on it.
resource "aws_iam_role" "server" {
  name = "${var.project}-server"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "server" {
  for_each = toset([
    "AmazonSSMManagedInstanceCore", # log in with Session Manager
    "CloudWatchAgentServerPolicy",  # send logs and metrics to CloudWatch
  ])

  role       = aws_iam_role.server.name
  policy_arn = "arn:aws:iam::aws:policy/${each.value}"
}

resource "aws_iam_instance_profile" "server" {
  name = "${var.project}-server"
  role = aws_iam_role.server.name
}

resource "aws_instance" "server" {
  ami                    = data.aws_ssm_parameter.amazon_linux.insecure_value
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.server.id]
  iam_instance_profile   = aws_iam_instance_profile.server.name

  root_block_device {
    volume_type = "gp3"
    volume_size = 30
    encrypted   = true
  }

  # Only accept signed requests (IMDSv2) for the server's own credentials.
  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  tags = { Name = "${var.project}-server" }

  # The server needs its internet route before it can reach Session Manager.
  depends_on = [
    aws_route_table_association.public,
    aws_iam_role_policy_attachment.server,
  ]

  # Do not rebuild the server when AWS publishes a newer image.
  lifecycle {
    ignore_changes = [ami]
  }
}
