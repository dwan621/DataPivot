import { ReloadOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Col,
  Descriptions,
  Form,
  InputNumber,
  Row,
  Space,
  Tag,
  Typography,
  message,
} from "antd";
import { useEffect, useState } from "react";

import { apiPut, useApi } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import { StatusTag, TypeTag } from "../../components/StatusTag";
import { useAuthStore } from "../auth/authStore";

interface RuntimeSettings {
  sla_hours: number;
  ingestion_batch_size: number;
  preview_limit: number;
  service_rate_limit_default: number;
}

interface EnvironmentInfo {
  app_env: string;
  app_version: string;
  scheduler_adapter: string;
  object_store: string;
  doris_host: string;
  doris_port: number;
  doris_database: string;
  ds_api_url: string;
  ds_project_name: string;
  minio_endpoint: string;
  minio_bucket: string;
  database_host: string;
  database_name: string;
}

interface SettingsData {
  runtime: RuntimeSettings;
  environment: EnvironmentInfo;
}

const HEALTH_LABELS: Record<string, string> = {
  database: "PostgreSQL",
  redis: "Redis",
  doris: "Doris",
  minio: "MinIO",
  scheduler: "调度器",
};

export function SettingsPage() {
  const token = useAuthStore((state) => state.accessToken);
  const { data, isLoading, isFetching, error, refetch } = useApi<SettingsData>("/system/settings");
  const {
    data: health,
    isLoading: healthLoading,
    isFetching: healthFetching,
    error: healthError,
    refetch: refetchHealth,
  } = useApi<Record<string, string>>("/system/health", ["/system/health"], {
    refetchInterval: 30000,
  });
  const [form] = Form.useForm();
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (data) {
      form.setFieldsValue(data.runtime);
    }
  }, [data, form]);

  const save = async (values: RuntimeSettings) => {
    setSaving(true);
    try {
      await apiPut<RuntimeSettings>("/system/settings", values, token);
      message.success("运行时参数已保存");
      await refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const environment = data?.environment;

  return (
    <>
      <PageHeader
        title="系统设置"
        description="查看运行环境与依赖健康状态，调整采集、预览和数据服务的运行时参数。"
        extra={
          <Button
            icon={<ReloadOutlined />}
            loading={isFetching || healthFetching}
            onClick={() => {
              void refetch();
              void refetchHealth();
            }}
          >
            刷新
          </Button>
        }
      />

      <QueryError error={error} onRetry={() => refetch()} />

      <Row gutter={[16, 16]}>
        <Col xs={24} xl={14}>
          <Card title="环境信息" loading={isLoading}>
            <Descriptions column={2} size="small">
              <Descriptions.Item label="环境">
                <Tag color={environment?.app_env === "prod" ? "red" : "blue"}>
                  {environment?.app_env ?? "-"}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="版本">{environment?.app_version ?? "-"}</Descriptions.Item>
              <Descriptions.Item label="调度适配器">
                <TypeTag value={environment?.scheduler_adapter} />
              </Descriptions.Item>
              <Descriptions.Item label="对象存储">
                <TypeTag value={environment?.object_store} />
              </Descriptions.Item>
              <Descriptions.Item label="PostgreSQL">
                {environment ? `${environment.database_host} / ${environment.database_name}` : "-"}
              </Descriptions.Item>
              <Descriptions.Item label="Doris">
                {environment
                  ? `${environment.doris_host}:${environment.doris_port} / ${environment.doris_database}`
                  : "-"}
              </Descriptions.Item>
              <Descriptions.Item label="DS API">{environment?.ds_api_url ?? "-"}</Descriptions.Item>
              <Descriptions.Item label="DS 项目">
                {environment?.ds_project_name ?? "-"}
              </Descriptions.Item>
              <Descriptions.Item label="MinIO" span={2}>
                {environment ? `${environment.minio_endpoint} / ${environment.minio_bucket}` : "-"}
              </Descriptions.Item>
            </Descriptions>
          </Card>
        </Col>
        <Col xs={24} xl={10}>
          <Card
            title="运行时参数"
            extra={
              <Button type="primary" loading={saving} onClick={() => form.submit()}>
                保存
              </Button>
            }
          >
            <Form form={form} layout="vertical" onFinish={save}>
              <Form.Item name="sla_hours" label="SLA 阈值（小时）" extra="用于新鲜度与超时判断">
                <InputNumber min={1} max={720} style={{ width: "100%" }} />
              </Form.Item>
              <Form.Item
                name="ingestion_batch_size"
                label="采集批大小"
                extra="单次采集写入的最大行数"
              >
                <InputNumber min={100} max={100000} style={{ width: "100%" }} />
              </Form.Item>
              <Form.Item name="preview_limit" label="预览限行" extra="数据预览默认返回的最大行数">
                <InputNumber min={10} max={1000} style={{ width: "100%" }} />
              </Form.Item>
              <Form.Item
                name="service_rate_limit_default"
                label="数据服务默认限流（次/分钟）"
                extra="新建 API 时的默认限流值"
              >
                <InputNumber min={1} max={10000} style={{ width: "100%" }} />
              </Form.Item>
              <Button type="primary" htmlType="submit" loading={saving} block>
                保存运行时参数
              </Button>
            </Form>
          </Card>
          <Card
            title="健康检查"
            style={{ marginTop: 16 }}
            loading={healthLoading}
            extra={
              <Space>
                <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                  每 30 秒自动刷新
                </Typography.Text>
                <Button
                  size="small"
                  icon={<ReloadOutlined />}
                  loading={healthFetching}
                  onClick={() => refetchHealth()}
                >
                  刷新
                </Button>
              </Space>
            }
          >
            <QueryError error={healthError} onRetry={() => refetchHealth()} />
            <Space wrap>
              {Object.entries(health ?? {}).map(([name, status]) => (
                <Space key={name} size={6}>
                  <Typography.Text>{HEALTH_LABELS[name] ?? name}</Typography.Text>
                  <StatusTag status={status === "ok" ? "ok" : "down"} />
                </Space>
              ))}
            </Space>
          </Card>
        </Col>
      </Row>
    </>
  );
}
