CREATE DATABASE IF NOT EXISTS datapivot_source
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_0900_ai_ci;

USE datapivot_source;

CREATE TABLE IF NOT EXISTS org (
  org_id VARCHAR(32) PRIMARY KEY,
  org_name VARCHAR(128) NOT NULL,
  org_type VARCHAR(32) NOT NULL,
  parent_id VARCHAR(32) NULL,
  region_code VARCHAR(16) NOT NULL,
  business_line VARCHAR(64) NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'active',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY ix_org_region (region_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS customer (
  customer_id VARCHAR(32) PRIMARY KEY,
  customer_name VARCHAR(128) NOT NULL,
  customer_type VARCHAR(32) NOT NULL,
  industry VARCHAR(64) NULL,
  region_code VARCHAR(16) NOT NULL,
  contact_name VARCHAR(64) NULL,
  contact_phone VARCHAR(32) NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'active',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY ix_customer_region (region_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS supplier (
  supplier_id VARCHAR(32) PRIMARY KEY,
  supplier_name VARCHAR(128) NOT NULL,
  supplier_type VARCHAR(32) NOT NULL,
  region_code VARCHAR(16) NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'active',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY ix_supplier_region (region_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS project (
  project_id VARCHAR(32) PRIMARY KEY,
  project_code VARCHAR(64) NOT NULL UNIQUE,
  project_name VARCHAR(256) NOT NULL,
  org_id VARCHAR(32) NOT NULL,
  region_code VARCHAR(16) NOT NULL,
  business_line VARCHAR(64) NOT NULL,
  customer_id VARCHAR(32) NOT NULL,
  project_type VARCHAR(64) NOT NULL,
  status VARCHAR(32) NOT NULL,
  planned_start_date DATE NOT NULL,
  planned_end_date DATE NOT NULL,
  actual_start_date DATE NULL,
  actual_end_date DATE NULL,
  budget_cost DECIMAL(18,2) NOT NULL DEFAULT 0,
  manager_name VARCHAR(64) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY ix_project_org (org_id),
  KEY ix_project_customer (customer_id),
  KEY ix_project_region (region_code),
  KEY ix_project_updated (updated_at),
  CONSTRAINT fk_project_org FOREIGN KEY (org_id) REFERENCES org (org_id),
  CONSTRAINT fk_project_customer FOREIGN KEY (customer_id) REFERENCES customer (customer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS contract (
  contract_id VARCHAR(32) PRIMARY KEY,
  contract_code VARCHAR(64) NOT NULL UNIQUE,
  project_id VARCHAR(32) NOT NULL,
  customer_id VARCHAR(32) NOT NULL,
  contract_type VARCHAR(32) NOT NULL,
  sign_date DATE NOT NULL,
  contract_amount DECIMAL(18,2) NOT NULL,
  tax_rate DECIMAL(5,4) NOT NULL DEFAULT 0,
  status VARCHAR(32) NOT NULL,
  owner_org_id VARCHAR(32) NOT NULL,
  owner_name VARCHAR(64) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY ix_contract_project (project_id),
  KEY ix_contract_customer (customer_id),
  KEY ix_contract_updated (updated_at),
  CONSTRAINT fk_contract_project FOREIGN KEY (project_id) REFERENCES project (project_id),
  CONSTRAINT fk_contract_customer FOREIGN KEY (customer_id) REFERENCES customer (customer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS subcontract (
  subcontract_id VARCHAR(32) PRIMARY KEY,
  project_id VARCHAR(32) NOT NULL,
  supplier_id VARCHAR(32) NOT NULL,
  sign_date DATE NOT NULL,
  subcontract_amount DECIMAL(18,2) NOT NULL,
  status VARCHAR(32) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY ix_subcontract_project (project_id),
  KEY ix_subcontract_supplier (supplier_id),
  CONSTRAINT fk_subcontract_project FOREIGN KEY (project_id) REFERENCES project (project_id),
  CONSTRAINT fk_subcontract_supplier FOREIGN KEY (supplier_id) REFERENCES supplier (supplier_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS project_progress (
  progress_id VARCHAR(32) PRIMARY KEY,
  project_id VARCHAR(32) NOT NULL,
  report_date DATE NOT NULL,
  planned_progress DECIMAL(9,4) NOT NULL,
  actual_progress DECIMAL(9,4) NOT NULL,
  output_value DECIMAL(18,2) NOT NULL,
  reported_by VARCHAR(64) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_progress_project_date (project_id, report_date),
  KEY ix_progress_date (report_date),
  KEY ix_progress_updated (updated_at),
  CONSTRAINT fk_progress_project FOREIGN KEY (project_id) REFERENCES project (project_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS settlement (
  settlement_id VARCHAR(32) PRIMARY KEY,
  project_id VARCHAR(32) NOT NULL,
  contract_id VARCHAR(32) NOT NULL,
  settlement_date DATE NOT NULL,
  settlement_amount DECIMAL(18,2) NOT NULL,
  revenue_amount DECIMAL(18,2) NOT NULL,
  status VARCHAR(32) NOT NULL,
  approved_date DATE NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY ix_settlement_project (project_id),
  KEY ix_settlement_contract (contract_id),
  KEY ix_settlement_date (settlement_date),
  KEY ix_settlement_updated (updated_at),
  CONSTRAINT fk_settlement_project FOREIGN KEY (project_id) REFERENCES project (project_id),
  CONSTRAINT fk_settlement_contract FOREIGN KEY (contract_id) REFERENCES contract (contract_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS payment (
  payment_id VARCHAR(32) PRIMARY KEY,
  project_id VARCHAR(32) NOT NULL,
  contract_id VARCHAR(32) NOT NULL,
  settlement_id VARCHAR(32) NULL,
  payment_date DATE NOT NULL,
  payment_amount DECIMAL(18,2) NOT NULL,
  payment_type VARCHAR(32) NOT NULL,
  payer_name VARCHAR(128) NULL,
  status VARCHAR(32) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY ix_payment_project (project_id),
  KEY ix_payment_contract (contract_id),
  KEY ix_payment_settlement (settlement_id),
  KEY ix_payment_date (payment_date),
  KEY ix_payment_updated (updated_at),
  CONSTRAINT fk_payment_project FOREIGN KEY (project_id) REFERENCES project (project_id),
  CONSTRAINT fk_payment_contract FOREIGN KEY (contract_id) REFERENCES contract (contract_id),
  CONSTRAINT fk_payment_settlement FOREIGN KEY (settlement_id) REFERENCES settlement (settlement_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS cost (
  cost_id VARCHAR(32) PRIMARY KEY,
  project_id VARCHAR(32) NOT NULL,
  cost_date DATE NOT NULL,
  cost_type VARCHAR(32) NOT NULL,
  amount DECIMAL(18,2) NOT NULL,
  supplier_id VARCHAR(32) NULL,
  description VARCHAR(256) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY ix_cost_project (project_id),
  KEY ix_cost_supplier (supplier_id),
  KEY ix_cost_date (cost_date),
  KEY ix_cost_updated (updated_at),
  CONSTRAINT fk_cost_project FOREIGN KEY (project_id) REFERENCES project (project_id),
  CONSTRAINT fk_cost_supplier FOREIGN KEY (supplier_id) REFERENCES supplier (supplier_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
