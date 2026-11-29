"""
Enterprise Demo Database Catalog
Provides real structural schema metadata and sample rows representing
NETRAA enterprise system across MySQL UAT and Oracle / PG / MSSQL PROD.
"""

DEMO_SOURCE_METADATA = {
    "engine": "mysql",
    "version": "8.0.33",
    "database": "NETRAA",
    "tables": {
        "USER_MASTER": {
            "name": "USER_MASTER",
            "columns": {
                "ID": {"name": "ID", "data_type": "BIGINT", "raw_type": "bigint(20)", "nullable": False, "default_value": None, "is_pk": True},
                "USERNAME": {"name": "USERNAME", "data_type": "VARCHAR", "raw_type": "varchar(100)", "char_length": 100, "nullable": False, "default_value": None, "is_pk": False},
                "EMAIL": {"name": "EMAIL", "data_type": "VARCHAR", "raw_type": "varchar(255)", "char_length": 255, "nullable": False, "default_value": None, "is_pk": False},
                "STATUS_FLAG": {"name": "STATUS_FLAG", "data_type": "TINYINT", "raw_type": "tinyint(1)", "nullable": False, "default_value": "1", "is_pk": False},
                "USER_TYPE_ID": {"name": "USER_TYPE_ID", "data_type": "INT", "raw_type": "int(11)", "nullable": True, "default_value": None, "is_pk": False},
                "CREATED_AT": {"name": "CREATED_AT", "data_type": "DATETIME", "raw_type": "datetime", "nullable": False, "default_value": "CURRENT_TIMESTAMP", "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {
                "IDX_USER_EMAIL": {"name": "IDX_USER_EMAIL", "columns": ["EMAIL"], "unique": True}
            },
            "foreign_keys": {
                "FK_USER_TYPE": {"name": "FK_USER_TYPE", "column": "USER_TYPE_ID", "ref_table": "USER_TYPE_CRUD_MAPPING", "ref_column": "ID"}
            },
            "row_count": 2481
        },
        "USER_TYPE_CRUD_MAPPING": {
            "name": "USER_TYPE_CRUD_MAPPING",
            "columns": {
                "ID": {"name": "ID", "data_type": "INT", "raw_type": "int(11)", "nullable": False, "default_value": None, "is_pk": True},
                "USER_TYPE": {"name": "USER_TYPE", "data_type": "VARCHAR", "raw_type": "varchar(50)", "char_length": 50, "nullable": False, "default_value": None, "is_pk": False},
                "CAN_CREATE": {"name": "CAN_CREATE", "data_type": "TINYINT", "raw_type": "tinyint(1)", "nullable": False, "default_value": "0", "is_pk": False},
                "CAN_READ": {"name": "CAN_READ", "data_type": "TINYINT", "raw_type": "tinyint(1)", "nullable": False, "default_value": "1", "is_pk": False},
                "CAN_UPDATE": {"name": "CAN_UPDATE", "data_type": "TINYINT", "raw_type": "tinyint(1)", "nullable": False, "default_value": "0", "is_pk": False},
                "CAN_DELETE": {"name": "CAN_DELETE", "data_type": "TINYINT", "raw_type": "tinyint(1)", "nullable": False, "default_value": "0", "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {},
            "foreign_keys": {},
            "row_count": 14
        },
        "FEATURE_MASTER": {
            "name": "FEATURE_MASTER",
            "columns": {
                "ID": {"name": "ID", "data_type": "INT", "raw_type": "int(11)", "nullable": False, "default_value": None, "is_pk": True},
                "FEATURE_CODE": {"name": "FEATURE_CODE", "data_type": "VARCHAR", "raw_type": "varchar(50)", "char_length": 50, "nullable": False, "default_value": None, "is_pk": False},
                "DESCRIPTION": {"name": "DESCRIPTION", "data_type": "VARCHAR", "raw_type": "varchar(255)", "char_length": 255, "nullable": True, "default_value": None, "is_pk": False},
                "IS_ENABLED": {"name": "IS_ENABLED", "data_type": "TINYINT", "raw_type": "tinyint(1)", "nullable": False, "default_value": "1", "is_pk": False},
                "METADATA_JSON": {"name": "METADATA_JSON", "data_type": "JSON", "raw_type": "json", "nullable": True, "default_value": None, "is_pk": False},
                "UPDATED_AT": {"name": "UPDATED_AT", "data_type": "DATETIME", "raw_type": "datetime", "nullable": False, "default_value": "CURRENT_TIMESTAMP", "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {},
            "foreign_keys": {},
            "row_count": 35
        },
        "SUB_FEATURE_MASTER": {
            "name": "SUB_FEATURE_MASTER",
            "columns": {
                "ID": {"name": "ID", "data_type": "INT", "raw_type": "int(11)", "nullable": False, "default_value": None, "is_pk": True},
                "FEATURE_ID": {"name": "FEATURE_ID", "data_type": "INT", "raw_type": "int(11)", "nullable": False, "default_value": None, "is_pk": False},
                "SUB_FEATURE_CODE": {"name": "SUB_FEATURE_CODE", "data_type": "VARCHAR", "raw_type": "varchar(50)", "char_length": 50, "nullable": False, "default_value": None, "is_pk": False},
                "CONFIG_VALUE": {"name": "CONFIG_VALUE", "data_type": "VARCHAR", "raw_type": "varchar(500)", "char_length": 500, "nullable": True, "default_value": None, "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {},
            "foreign_keys": {
                "FK_SUBFEATURE_FEATURE": {"name": "FK_SUBFEATURE_FEATURE", "column": "FEATURE_ID", "ref_table": "FEATURE_MASTER", "ref_column": "ID"}
            },
            "row_count": 82
        },
        "RUAMBOT_ALERTS": {
            "name": "RUAMBOT_ALERTS",
            "columns": {
                "ID": {"name": "ID", "data_type": "BIGINT", "raw_type": "bigint(20)", "nullable": False, "default_value": None, "is_pk": True},
                "ALERT_CODE": {"name": "ALERT_CODE", "data_type": "VARCHAR", "raw_type": "varchar(64)", "char_length": 64, "nullable": False, "default_value": None, "is_pk": False},
                "SEVERITY": {"name": "SEVERITY", "data_type": "VARCHAR", "raw_type": "varchar(20)", "char_length": 20, "nullable": False, "default_value": "'INFO'", "is_pk": False},
                "MESSAGE": {"name": "MESSAGE", "data_type": "VARCHAR", "raw_type": "varchar(1000)", "char_length": 1000, "nullable": False, "default_value": None, "is_pk": False},
                "CREATED_TIME": {"name": "CREATED_TIME", "data_type": "DATETIME", "raw_type": "datetime", "nullable": False, "default_value": "CURRENT_TIMESTAMP", "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {
                "IDX_ALERTS_CREATED": {"name": "IDX_ALERTS_CREATED", "columns": ["CREATED_TIME"], "unique": False}
            },
            "foreign_keys": {},
            "row_count": 4406
        },
        "CUSTOM_DASHBOARD_METRICS": {
            "name": "CUSTOM_DASHBOARD_METRICS",
            "columns": {
                "ID": {"name": "ID", "data_type": "BIGINT", "raw_type": "bigint(20)", "nullable": False, "default_value": None, "is_pk": True},
                "METRIC_NAME": {"name": "METRIC_NAME", "data_type": "VARCHAR", "raw_type": "varchar(128)", "char_length": 128, "nullable": False, "default_value": None, "is_pk": False},
                "METRIC_VALUE": {"name": "METRIC_VALUE", "data_type": "DECIMAL", "raw_type": "decimal(12,4)", "nullable": False, "default_value": "0.0000", "is_pk": False},
                "SAMPLE_COUNT": {"name": "SAMPLE_COUNT", "data_type": "INT", "raw_type": "int(11)", "nullable": False, "default_value": "1", "is_pk": False},
                "CAPTURED_AT": {"name": "CAPTURED_AT", "data_type": "DATETIME", "raw_type": "datetime", "nullable": False, "default_value": "CURRENT_TIMESTAMP", "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {},
            "foreign_keys": {},
            "row_count": 18904
        },
        "AUDIT_LOG_ARCHIVE": {
            "name": "AUDIT_LOG_ARCHIVE",
            "columns": {
                "ID": {"name": "ID", "data_type": "BIGINT", "raw_type": "bigint(20)", "nullable": False, "default_value": None, "is_pk": True},
                "ACTION_TYPE": {"name": "ACTION_TYPE", "data_type": "VARCHAR", "raw_type": "varchar(64)", "char_length": 64, "nullable": False, "default_value": None, "is_pk": False},
                "USER_ID": {"name": "USER_ID", "data_type": "BIGINT", "raw_type": "bigint(20)", "nullable": True, "default_value": None, "is_pk": False},
                "PAYLOAD": {"name": "PAYLOAD", "data_type": "TEXT", "raw_type": "text", "nullable": True, "default_value": None, "is_pk": False},
                "CREATED_AT": {"name": "CREATED_AT", "data_type": "DATETIME", "raw_type": "datetime", "nullable": False, "default_value": "CURRENT_TIMESTAMP", "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {},
            "foreign_keys": {},
            "row_count": 12500
        }
    }
}

DEMO_TARGET_METADATA = {
    "engine": "oracle",
    "version": "19.3.0.0.0",
    "database": "XEPDB1",
    "tables": {
        "USER_MASTER": {
            "name": "USER_MASTER",
            "columns": {
                "ID": {"name": "ID", "data_type": "NUMBER", "raw_type": "NUMBER(19)", "nullable": False, "default_value": None, "is_pk": True},
                "USERNAME": {"name": "USERNAME", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(100)", "char_length": 100, "nullable": False, "default_value": None, "is_pk": False},
                "EMAIL": {"name": "EMAIL", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(255)", "char_length": 255, "nullable": False, "default_value": None, "is_pk": False},
                "STATUS_FLAG": {"name": "STATUS_FLAG", "data_type": "NUMBER", "raw_type": "NUMBER(1)", "nullable": True, "default_value": None, "is_pk": False},  # Mismatch: Nullable & default difference
                "USER_TYPE_ID": {"name": "USER_TYPE_ID", "data_type": "NUMBER", "raw_type": "NUMBER(10)", "nullable": True, "default_value": None, "is_pk": False},
                "CREATED_AT": {"name": "CREATED_AT", "data_type": "TIMESTAMP", "raw_type": "TIMESTAMP(6)", "nullable": False, "default_value": "CURRENT_TIMESTAMP", "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {
                "IDX_USER_EMAIL": {"name": "IDX_USER_EMAIL", "columns": ["EMAIL"], "unique": True}
            },
            "foreign_keys": {
                "FK_USER_TYPE": {"name": "FK_USER_TYPE", "column": "USER_TYPE_ID", "ref_table": "USER_TYPE_CRUD_MAPPING", "ref_column": "ID"}
            },
            "row_count": 2480
        },
        "USER_TYPE_CRUD_MAPPING": {
            "name": "USER_TYPE_CRUD_MAPPING",
            "columns": {
                "ID": {"name": "ID", "data_type": "NUMBER", "raw_type": "NUMBER(10)", "nullable": False, "default_value": None, "is_pk": True},
                "USER_TYPE": {"name": "USER_TYPE", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(50)", "char_length": 50, "nullable": False, "default_value": None, "is_pk": False},
                "CAN_CREATE": {"name": "CAN_CREATE", "data_type": "NUMBER", "raw_type": "NUMBER(1)", "nullable": False, "default_value": "0", "is_pk": False},
                "CAN_READ": {"name": "CAN_READ", "data_type": "NUMBER", "raw_type": "NUMBER(1)", "nullable": False, "default_value": "1", "is_pk": False},
                "CAN_UPDATE": {"name": "CAN_UPDATE", "data_type": "NUMBER", "raw_type": "NUMBER(1)", "nullable": False, "default_value": "0", "is_pk": False},
                "CAN_DELETE": {"name": "CAN_DELETE", "data_type": "NUMBER", "raw_type": "NUMBER(1)", "nullable": False, "default_value": "0", "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {},
            "foreign_keys": {},
            "row_count": 13  # Missing row ID 12
        },
        "FEATURE_MASTER": {
            "name": "FEATURE_MASTER",
            "columns": {
                "ID": {"name": "ID", "data_type": "NUMBER", "raw_type": "NUMBER(10)", "nullable": False, "default_value": None, "is_pk": True},
                "FEATURE_CODE": {"name": "FEATURE_CODE", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(50)", "char_length": 50, "nullable": False, "default_value": None, "is_pk": False},
                "DESCRIPTION": {"name": "DESCRIPTION", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(255)", "char_length": 255, "nullable": True, "default_value": None, "is_pk": False},
                "IS_ENABLED": {"name": "IS_ENABLED", "data_type": "NUMBER", "raw_type": "NUMBER(1)", "nullable": False, "default_value": "1", "is_pk": False},
                "METADATA_JSON": {"name": "METADATA_JSON", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(4000)", "char_length": 4000, "nullable": True, "default_value": None, "is_pk": False}, # Mismatch: VARCHAR2(4000) vs JSON/CLOB
                "UPDATED_AT": {"name": "UPDATED_AT", "data_type": "TIMESTAMP", "raw_type": "TIMESTAMP(6)", "nullable": False, "default_value": "CURRENT_TIMESTAMP", "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {},
            "foreign_keys": {},
            "row_count": 35
        },
        "SUB_FEATURE_MASTER": {
            "name": "SUB_FEATURE_MASTER",
            "columns": {
                "ID": {"name": "ID", "data_type": "NUMBER", "raw_type": "NUMBER(10)", "nullable": False, "default_value": None, "is_pk": True},
                "FEATURE_ID": {"name": "FEATURE_ID", "data_type": "NUMBER", "raw_type": "NUMBER(10)", "nullable": False, "default_value": None, "is_pk": False},
                "SUB_FEATURE_CODE": {"name": "SUB_FEATURE_CODE", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(50)", "char_length": 50, "nullable": False, "default_value": None, "is_pk": False},
                "CONFIG_VALUE": {"name": "CONFIG_VALUE", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(500)", "char_length": 500, "nullable": True, "default_value": None, "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {},
            "foreign_keys": {},  # Mismatch: Missing FK_SUBFEATURE_FEATURE
            "row_count": 82
        },
        "RUAMBOT_ALERTS": {
            "name": "RUAMBOT_ALERTS",
            "columns": {
                "ID": {"name": "ID", "data_type": "NUMBER", "raw_type": "NUMBER(19)", "nullable": False, "default_value": None, "is_pk": True},
                "ALERT_CODE": {"name": "ALERT_CODE", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(64)", "char_length": 64, "nullable": False, "default_value": None, "is_pk": False},
                "SEVERITY": {"name": "SEVERITY", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(20)", "char_length": 20, "nullable": False, "default_value": "'INFO'", "is_pk": False},
                "MESSAGE": {"name": "MESSAGE", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(1000)", "char_length": 1000, "nullable": False, "default_value": None, "is_pk": False},
                "CREATED_TIME": {"name": "CREATED_TIME", "data_type": "TIMESTAMP", "raw_type": "TIMESTAMP(6)", "nullable": False, "default_value": "CURRENT_TIMESTAMP", "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {},  # Mismatch: Missing IDX_ALERTS_CREATED
            "foreign_keys": {},
            "row_count": 4406
        },
        "CUSTOM_DASHBOARD_METRICS": {
            "name": "CUSTOM_DASHBOARD_METRICS",
            "columns": {
                "ID": {"name": "ID", "data_type": "NUMBER", "raw_type": "NUMBER(19)", "nullable": False, "default_value": None, "is_pk": True},
                "METRIC_NAME": {"name": "METRIC_NAME", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(128)", "char_length": 128, "nullable": False, "default_value": None, "is_pk": False},
                "METRIC_VALUE": {"name": "METRIC_VALUE", "data_type": "NUMBER", "raw_type": "NUMBER(12,4)", "nullable": False, "default_value": "0", "is_pk": False},
                "SAMPLE_COUNT": {"name": "SAMPLE_COUNT", "data_type": "NUMBER", "raw_type": "NUMBER(10)", "nullable": False, "default_value": "1", "is_pk": False},
                "CAPTURED_AT": {"name": "CAPTURED_AT", "data_type": "TIMESTAMP", "raw_type": "TIMESTAMP(6)", "nullable": False, "default_value": "CURRENT_TIMESTAMP", "is_pk": False}
            },
            "primary_key": ["ID"],
            "indexes": {},
            "foreign_keys": {},
            "row_count": 18904
        },
        "TEMP_SESSION_CACHE": {  # Extra table on target
            "name": "TEMP_SESSION_CACHE",
            "columns": {
                "SESSION_ID": {"name": "SESSION_ID", "data_type": "VARCHAR2", "raw_type": "VARCHAR2(64)", "char_length": 64, "nullable": False, "default_value": None, "is_pk": True},
                "SESSION_DATA": {"name": "SESSION_DATA", "data_type": "CLOB", "raw_type": "CLOB", "nullable": True, "default_value": None, "is_pk": False},
                "EXPIRES_AT": {"name": "EXPIRES_AT", "data_type": "TIMESTAMP", "raw_type": "TIMESTAMP(6)", "nullable": False, "default_value": None, "is_pk": False}
            },
            "primary_key": ["SESSION_ID"],
            "indexes": {},
            "foreign_keys": {},
            "row_count": 420
        }
    }
    # Note: AUDIT_LOG_ARCHIVE is missing on Target!
}

DEMO_SOURCE_DATA = {
    "FEATURE_MASTER": [
        {"ID": 101, "FEATURE_CODE": "AUTH_OIDC", "DESCRIPTION": "OpenID Connect SSO integration", "IS_ENABLED": 1, "METADATA_JSON": '{"provider":"google","claim":"email"}', "UPDATED_AT": "2026-11-01 10:00:00"},
        {"ID": 102, "FEATURE_CODE": "AUDIT_EXPORT", "DESCRIPTION": "Audit log Excel/PDF export service", "IS_ENABLED": 1, "METADATA_JSON": '{"formats":["html","xlsx","pdf"]}', "UPDATED_AT": "2026-11-02 11:30:00"},
        {"ID": 103, "FEATURE_CODE": "RATE_LIMITER", "DESCRIPTION": "API request throttling middleware", "IS_ENABLED": 1, "METADATA_JSON": '{"rpm":1200,"burst":1500}', "UPDATED_AT": "2026-11-04 09:15:00"},
        {"ID": 104, "FEATURE_CODE": "AUTH_MFA", "DESCRIPTION": "Multi-factor authentication gate", "IS_ENABLED": 1, "METADATA_JSON": '{"enforce_admins":true}', "UPDATED_AT": "2026-11-08 14:20:00"},
        {"ID": 105, "FEATURE_CODE": "DARK_MODE", "DESCRIPTION": "Modern developer dark theme toggle", "IS_ENABLED": 1, "METADATA_JSON": '{"default":"system"}', "UPDATED_AT": "2026-11-09 18:45:00"}
    ],
    "USER_TYPE_CRUD_MAPPING": [
        {"ID": 1, "USER_TYPE": "SUPER_ADMIN", "CAN_CREATE": 1, "CAN_READ": 1, "CAN_UPDATE": 1, "CAN_DELETE": 1},
        {"ID": 2, "USER_TYPE": "OPERATOR", "CAN_CREATE": 1, "CAN_READ": 1, "CAN_UPDATE": 1, "CAN_DELETE": 0},
        {"ID": 3, "USER_TYPE": "AUDITOR", "CAN_CREATE": 0, "CAN_READ": 1, "CAN_UPDATE": 0, "CAN_DELETE": 0},
        {"ID": 12, "USER_TYPE": "ROLE_SECURITY_ADMIN", "CAN_CREATE": 1, "CAN_READ": 1, "CAN_UPDATE": 1, "CAN_DELETE": 1}  # Missing on target
    ],
    "CUSTOM_DASHBOARD_METRICS": [
        {"ID": 8801, "METRIC_NAME": "LATENCY_P50", "METRIC_VALUE": 12.3, "SAMPLE_COUNT": 154200, "CAPTURED_AT": "2026-11-10 12:00:00"},
        {"ID": 8802, "METRIC_NAME": "LATENCY_P99", "METRIC_VALUE": 42.5, "SAMPLE_COUNT": 154200, "CAPTURED_AT": "2026-11-10 12:00:00"},
        {"ID": 8803, "METRIC_NAME": "HTTP_5XX_RATE", "METRIC_VALUE": 0.0002, "SAMPLE_COUNT": 154200, "CAPTURED_AT": "2026-11-10 12:00:00"}
    ]
}

DEMO_TARGET_DATA = {
    "FEATURE_MASTER": [
        {"ID": 101, "FEATURE_CODE": "AUTH_OIDC", "DESCRIPTION": "OpenID Connect SSO integration", "IS_ENABLED": 1, "METADATA_JSON": '{"provider":"google","claim":"email"}', "UPDATED_AT": "2026-11-01 10:00:00"},
        {"ID": 102, "FEATURE_CODE": "AUDIT_EXPORT", "DESCRIPTION": "Audit log Excel/PDF export service", "IS_ENABLED": 1, "METADATA_JSON": '{"formats":["html","xlsx","pdf"]}', "UPDATED_AT": "2026-11-02 11:30:00"},
        {"ID": 103, "FEATURE_CODE": "RATE_LIMITER", "DESCRIPTION": "API request throttling middleware", "IS_ENABLED": 1, "METADATA_JSON": '{"rpm":1200,"burst":1500}', "UPDATED_AT": "2026-11-04 09:15:00"},
        {"ID": 104, "FEATURE_CODE": "AUTH_MFA", "DESCRIPTION": "Multi-factor authentication gate", "IS_ENABLED": 0, "METADATA_JSON": '{"enforce_admins":false}', "UPDATED_AT": "2026-10-12 09:15:00"},  # Mismatch: IS_ENABLED=0 vs 1
        {"ID": 105, "FEATURE_CODE": "DARK_MODE", "DESCRIPTION": "Modern developer dark theme toggle", "IS_ENABLED": 1, "METADATA_JSON": '{"default":"system"}', "UPDATED_AT": "2026-11-09 18:45:00"}
    ],
    "USER_TYPE_CRUD_MAPPING": [
        {"ID": 1, "USER_TYPE": "SUPER_ADMIN", "CAN_CREATE": 1, "CAN_READ": 1, "CAN_UPDATE": 1, "CAN_DELETE": 1},
        {"ID": 2, "USER_TYPE": "OPERATOR", "CAN_CREATE": 1, "CAN_READ": 1, "CAN_UPDATE": 1, "CAN_DELETE": 0},
        {"ID": 3, "USER_TYPE": "AUDITOR", "CAN_CREATE": 0, "CAN_READ": 1, "CAN_UPDATE": 0, "CAN_DELETE": 0}
        # ID 12 missing on Target!
    ],
    "CUSTOM_DASHBOARD_METRICS": [
        {"ID": 8801, "METRIC_NAME": "LATENCY_P50", "METRIC_VALUE": 12.3, "SAMPLE_COUNT": 154200, "CAPTURED_AT": "2026-11-10 12:00:00"},
        {"ID": 8802, "METRIC_NAME": "LATENCY_P99", "METRIC_VALUE": 58.1, "SAMPLE_COUNT": 142000, "CAPTURED_AT": "2026-10-05 08:30:00"},  # Mismatch: 58.1 vs 42.5
        {"ID": 8803, "METRIC_NAME": "HTTP_5XX_RATE", "METRIC_VALUE": 0.0002, "SAMPLE_COUNT": 154200, "CAPTURED_AT": "2026-11-10 12:00:00"}
    ]
}

