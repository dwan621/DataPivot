import {
  Alert,
  Button,
  Card,
  Divider,
  Form,
  Input,
  Modal,
  Select,
  Space,
  Typography,
} from "antd";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import {
  ApiError,
  fetchCaptcha,
  type CaptchaResponse,
  type DepartmentOption,
} from "../../api/client";
import { useAuthStore } from "./authStore";

export interface LoginValues {
  username: string;
  password: string;
  captcha_code?: string;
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
  const [captcha, setCaptcha] = useState<CaptchaResponse | null>(null);
  const [pending, setPending] = useState<LoginValues | null>(null);
  const [departments, setDepartments] = useState<DepartmentOption[]>([]);
  const [departmentOpen, setDepartmentOpen] = useState(false);
  const [selectedDepartment, setSelectedDepartment] = useState<string>();
  const [form] = Form.useForm<LoginValues>();
  const navigate = useNavigate();
  const login = useAuthStore((state) => state.login);

  const loadCaptcha = async () => {
    if (onSubmit) {
      return;
    }
    try {
      setCaptcha(await fetchCaptcha());
    } catch {
      setCaptcha(null);
    }
  };

  useEffect(() => {
    void loadCaptcha();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const doLogin = async (values: LoginValues, departmentId?: string) => {
    await login(values.username, values.password, {
      captchaId: captcha?.captcha_id,
      captchaCode: values.captcha_code,
      departmentId,
    });
    navigate("/portal", { replace: true });
  };

  const handleFinish = async (values: LoginValues) => {
    setError(null);
    setLoading(true);
    try {
      if (onSubmit) {
        await onSubmit(values);
        return;
      }
      await doLogin(values);
    } catch (reason) {
      if (reason instanceof ApiError && reason.code === "department_required") {
        const details = reason.details as
          | { departments?: DepartmentOption[] }
          | undefined;
        setPending(values);
        setDepartments(details?.departments ?? []);
        setSelectedDepartment(undefined);
        setDepartmentOpen(true);
        return;
      }
      setError(reason instanceof ApiError ? reason.message : "登录失败，请稍后重试");
      await loadCaptcha();
    } finally {
      setLoading(false);
    }
  };

  const submitDepartment = async () => {
    if (!pending || !selectedDepartment) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      await doLogin(pending, selectedDepartment);
    } catch (reason) {
      setDepartmentOpen(false);
      setError(reason instanceof ApiError ? reason.message : "登录失败，请稍后重试");
      await loadCaptcha();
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
            <Input.Password
              autoComplete="current-password"
              size="large"
              placeholder="请输入密码"
            />
          </Form.Item>
          {!onSubmit && captcha ? (
            <Form.Item
              label="验证码"
              name="captcha_code"
              rules={[{ required: true, message: "请输入验证码" }]}
            >
              <Space.Compact style={{ width: "100%" }}>
                <Input
                  size="large"
                  placeholder="请输入验证码"
                  autoComplete="off"
                  style={{ flex: 1 }}
                />
                <button
                  type="button"
                  aria-label="刷新验证码"
                  title="点击刷新验证码"
                  onClick={() => void loadCaptcha()}
                  style={{ border: "none", background: "transparent", cursor: "pointer" }}
                  dangerouslySetInnerHTML={{ __html: captcha.image }}
                />
              </Space.Compact>
            </Form.Item>
          ) : null}
          {captcha?.debug_code ? (
            <Typography.Paragraph type="secondary" style={{ marginTop: -12 }}>
              测试验证码：{captcha.debug_code}
            </Typography.Paragraph>
          ) : null}
          <Button type="primary" htmlType="submit" size="large" block loading={loading}>
            登录
          </Button>
        </Form>

        <div style={{ marginTop: 12, textAlign: "center" }}>
          <Typography.Text type="secondary">
            还没有账号？<Link to="/register">注册</Link>
          </Typography.Text>
        </div>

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

      <Modal
        title="选择登录部门"
        open={departmentOpen}
        confirmLoading={loading}
        okText="确认登录"
        onOk={submitDepartment}
        onCancel={() => setDepartmentOpen(false)}
        okButtonProps={{ disabled: !selectedDepartment }}
        destroyOnHidden
      >
        <Typography.Paragraph type="secondary">
          当前账号属于多个部门，请选择本次登录使用的部门。
        </Typography.Paragraph>
        <Select
          style={{ width: "100%" }}
          placeholder="请选择部门"
          value={selectedDepartment}
          onChange={setSelectedDepartment}
          options={departments.map((department) => ({
            value: department.id,
            label: `${department.name} (${department.code})`,
          }))}
        />
      </Modal>
    </div>
  );
}
