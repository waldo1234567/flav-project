terraform {
  cloud {
    organization = "test-terraform-waldo"

    workspaces {
      name = "flav-core-workspace"
    }

  }

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-northeast-1"
}

resource "aws_s3_bucket" "flav_assets" {
  bucket = "flav-assets-waldo"
}

resource "aws_dynamodb_table" "flav_personas" {
  name         = "flav_personas"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "persona_id"

  attribute {
    name = "persona_id"
    type = "S"
  }
}

resource "aws_dynamodb_table" "flav_conversations" {
  name         = "flav_conversations"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "persona_id"
  range_key    = "message_id"

  attribute {
    name = "persona_id"
    type = "S"
  }
  attribute {
    name = "message_id"
    type = "S"
  }
  attribute {
    name = "user_id"
    type = "S"
  }
  attribute {
    name = "timestamp"
    type = "S"
  }

  global_secondary_index {
    name            = "user_id-timestamp-index"
    hash_key        = "user_id"
    range_key       = "timestamp"
    projection_type = "ALL"
  }
}


resource "aws_dynamodb_table" "flav_metrics" {
  name         = "flav_metrics"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "persona_id"
  range_key    = "request_id"

  attribute {
    name = "persona_id"
    type = "S"
  }
  attribute {
    name = "request_id"
    type = "S"
  }
  attribute {
    name = "timestamp"
    type = "S"
  }

  global_secondary_index {
    name            = "timestamp-index"
    hash_key        = "persona_id"
    range_key       = "timestamp"
    projection_type = "ALL"
  }
}


resource "aws_dynamodb_table" "flav_trait_pool" {
  name         = "flav_trait_pool"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "trait_name"

  attribute {
    name = "trait_name"
    type = "S"
  }

  attribute {
    name = "pool_status"
    type = "S"
  }

  global_secondary_index {
    name               = "PoolStatusIndex"
    hash_key           = "pool_status"
    projection_type    = "ALL"
  }

}

resource "aws_dynamodb_table" "flav_persona_traits" {
  name         = "flav_persona_traits"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "persona_id"
  range_key    = "trait_name"
  attribute {
    name = "persona_id"
    type = "S"
  }

  attribute {
    name = "trait_name"
    type = "S"
  }
}

resource "aws_dynamodb_table" "flav_trait_influence" {
  name = "flav_trait_influence"
  billing_mode = "PAY_PER_REQUEST"
  hash_key = "persona_id"
  range_key = "message_id"

  attribute {
    name = "persona_id"
    type = "S"
  }

  attribute {
    name = "message_id"
    type = "S"
  }
}

resource "aws_dynamodb_table" "flav_query_patterns" {
  name         = "flav_query_patterns"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "pattern_id"

  attribute {
    name = "pattern_id"
    type = "S"
  }

  attribute {
    name = "persona_id"
    type = "S"
  }

  global_secondary_index {
    name  = "PersonaIndex"
    hash_key = "persona_id"
    projection_type = "ALL"
  }
}

resource "aws_dynamodb_table" "flav_pool_candidates" {
  name = "flav_pool_candidates"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "persona_id"
  range_key    = "candidate_id"

  attribute {
    name = "persona_id"
    type = "S"
  }

  attribute {
    name = "candidate_id"
    type = "S"
  }

}
