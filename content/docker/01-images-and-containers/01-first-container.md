---
title: 第一个容器
order: 1
summary: 用 docker run 启动第一个容器
tags: [Docker, 容器]
updated: 2026-12-13
draft: false
---

## 学习目标

- 理解镜像与容器的关系
- 能启动并查看一个容器

## 正文

容器是镜像运行起来的实例。

```bash
docker run hello-world
docker ps -a
```

## 常见错误

- `Cannot connect to the Docker daemon`：检查 Docker 服务是否已启动。
