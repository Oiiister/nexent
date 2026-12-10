"use client";

import React, { useCallback, useEffect, useState } from "react";
import { App, Button, Space, Table, Tag, Upload } from "antd";
import { ReloadOutlined, UploadOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";

const DOC_API =
  process.env.NEXT_PUBLIC_SAFETRACE_DOC_API || "http://127.0.0.1:8090";

interface KbRow {
  document_id: string;
  filename: string;
  size: number;
  created_at: string;
  parse_status?: string | null;
  index_status?: string | null;
  chunk_count: number;
}

const statusColor = (value?: string | null) => {
  if (value === "completed" || value === "done") return "green";
  if (value === "failed") return "red";
  if (value) return "blue";
  return "default";
};

export default function SafetraceKnowledgePage() {
  const { message } = App.useApp();
  const [rows, setRows] = useState<KbRow[]>([]);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    try {
      const response = await fetch(`${DOC_API}/api/v1/kb/documents`);
      if (!response.ok) return;
      const data = await response.json();
      setRows(data.items || []);
    } catch {
      // keep the previous rows while the service is unreachable
    }
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [load]);

  const handleUpload = async (file: File) => {
    setLoading(true);
    const form = new FormData();
    form.append("file", file);
    try {
      const response = await fetch(`${DOC_API}/api/v1/kb/uploads`, {
        method: "POST",
        body: form,
      });
      if (!response.ok) {
        throw new Error(await response.text());
      }
      message.success("已提交解析，完成后会自动建立证据索引");
      await load();
    } catch {
      message.error("上传失败，请检查文档服务是否可用");
    } finally {
      setLoading(false);
    }
    return false;
  };

  const columns: ColumnsType<KbRow> = [
    { title: "文档名称", dataIndex: "filename", key: "filename" },
    {
      title: "解析状态",
      dataIndex: "parse_status",
      key: "parse_status",
      render: (value: string) => <Tag color={statusColor(value)}>{value || "-"}</Tag>,
    },
    {
      title: "索引状态",
      dataIndex: "index_status",
      key: "index_status",
      render: (value: string) => <Tag color={statusColor(value)}>{value || "-"}</Tag>,
    },
    { title: "分片数", dataIndex: "chunk_count", key: "chunk_count" },
    { title: "上传时间", dataIndex: "created_at", key: "created_at" },
  ];

  return (
    <div className="p-6">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="m-0 text-base font-semibold">Safetrace 文档库</h2>
          <p className="m-0 mt-1 text-xs text-gray-500">
            上传后走 document_mcp 解析，完成后自动切块并写入证据索引。
          </p>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={load}>
            刷新
          </Button>
          <Upload
            accept=".pdf"
            showUploadList={false}
            beforeUpload={(file) => handleUpload(file as File)}
          >
            <Button type="primary" icon={<UploadOutlined />} loading={loading}>
              上传文档
            </Button>
          </Upload>
        </Space>
      </div>
      <Table
        rowKey="document_id"
        size="small"
        columns={columns}
        dataSource={rows}
        pagination={{ pageSize: 10 }}
      />
    </div>
  );
}
