---
title: Pod 与 Deployment
order: 1
summary: 理解 Kubernetes 最核心的两个对象
tags: [Kubernetes, Pod, Deployment]
updated: 2026-12-13
draft: false
---

## 学习目标

- 说出 Pod 的作用
- 理解 Deployment 如何管理 Pod

## 正文

Pod 是 Kubernetes 最小的调度单元，Deployment 负责声明期望的副本数量。

```bash
kubectl get pods
kubectl get deployments
```
