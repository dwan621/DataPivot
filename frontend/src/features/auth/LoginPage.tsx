import { Alert, Button, Card, Divider, Form, Input, Space, Typography } from "antd";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { ApiError } from "../../api/client";
import { useAuthStore } from "./authStore";

export interface LoginValues {
  username: string;
  password: string;
}

export interface LoginPageProps {
  onSubmit?: (values: LoginValues) => void | Promise<void>;
}

const DEMO_ACCOUNTS = [
  { username: "admin", role: "管理员" },
  { username: "ops", role: "数据运维" },
  { username: "engineer", role: "数据工程师" },
  { username: "analyst", role: "数据分析师" },
  { username: "viewer", role: "业务用户" },
];

const SHOW_DEMO_ACCOUNTS =
  import.meta.env.DEV || import.meta.env.VITE_SHOW_DEMO_ACCOUNTS === "true";

export function LoginPage({ onSubmit }: LoginPageProps) {
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [form] = Form.useForm<LoginValues>();
  const navigate = useNavigate();
  const login = useAuthStore((state) => state.login);

  const handleFinish = async (values: LoginValues) => {
    setError(null);
    setLoading(true);
    try {
      if (onSubmit) {
        await onSubmit(values);
        return;
      }
      await login(values.username, values.password);
      navigate("/", { replace: true });
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "登录失败，请稍后重试");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: "linear-gradient(135deg,#0B1F1A 0%,#0F6B5C 100%)",
        padding: 24,
      }}
    >
      <Card style={{ width: 440, boxShadow: "0 20px 60px rgba(0,0,0,0.25)" }}>
        <Typography.Title level={2} style={{ marginBottom: 4 }}>
          DataPivot
        </Typography.Title>
        <Typography.Paragraph type="secondary" style={{ marginBottom: 24 }}>
          通信工程项目经营数据中台
        </Typography.Paragraph>

        {error ? (
          <Alert type="error" message={error} showIcon style={{ marginBottom: 16 }} />
        ) : null}

        <Form<LoginValues>
          form={form}
          layout="vertical"
          onFinish={handleFinish}
          requiredMark={false}
        >
          <Form.Item
            label="用户名"
            name="username"
            rules={[{ required: true, message: "请输入用户名" }]}
          >
            <Input autoComplete="username" size="large" placeholder="请输入用户名" />
          </Form.Item>
          <Form.Item
            label="密码"
            name="password"
            rules={[{ required: true, message: "请输入密码" }]}
          >
            <Input.Password autoComplete="current-password" size="large" placeholder="请输入密码" />
          </Form.Item>
          <Button type="primary" htmlType="submit" size="large" block loading={loading}>
            登录
          </Button>
        </Form>

        {SHOW_DEMO_ACCOUNTS ? (
          <>
            <Divider plain style={{ margin: "20px 0 12px", color: "#6b7280" }}>
              演示账号（点击填充，统一密码 123456）
            </Divider>
            <Space wrap size={[6, 6]}>
              {DEMO_ACCOUNTS.map((account) => (
                <Button
                  key={account.username}
                  size="small"
                  onClick={() =>
                    form.setFieldsValue({
                      username: account.username,
                      password: "123456",
                    })
                  }
                >
                  {account.role} · {account.username}
                </Button>
              ))}
            </Space>
          </>
        ) : null}
      </Card>
    </div>
  );
}
