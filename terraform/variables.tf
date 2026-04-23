variable "aws_region" {
  description = "AWS Region"
  type        = string
  default     = "us-east-1"
}

variable "deployment_mode" {
  description = "Deployment mode for the private inference node: gpu (vLLM) or cpu (LightGBM benchmark API)"
  type        = string
  default     = "gpu"

  validation {
    condition     = contains(["cpu", "gpu"], lower(var.deployment_mode))
    error_message = "deployment_mode must be either cpu or gpu."
  }
}

variable "instance_type" {
  description = "Optional EC2 instance type override. Leave empty to use the mode-specific default."
  type        = string
  default     = ""
}

variable "hf_token" {
  description = "Hugging Face Token for gated GPU models like Gemma. Only required in gpu mode."
  type        = string
  sensitive   = true
  default     = ""
}

variable "model_id" {
  description = "Hugging Face Model ID to serve in gpu mode"
  type        = string
  default     = "google/gemma-4-E2B-it"
}

variable "kaggle_api_token" {
  description = "Kaggle API token copied from https://www.kaggle.com/settings. Only required in cpu mode."
  type        = string
  sensitive   = true
  default     = ""
}

variable "kaggle_dataset" {
  description = "Kaggle dataset slug used by the CPU benchmark"
  type        = string
  default     = "mlg-ulb/creditcardfraud"
}

variable "kaggle_dataset_file" {
  description = "CSV file expected after downloading the Kaggle dataset"
  type        = string
  default     = "creditcard.csv"
}
