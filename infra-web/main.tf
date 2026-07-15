terraform {
  cloud {
    organization = "test-terraform-waldo"

    workspaces {
      name = "flav-web-terminal-workspace"
    }
  }

  required_providers {
    aws = {
        source = "hashicorp/aws"
        version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-northeast-1"
}


