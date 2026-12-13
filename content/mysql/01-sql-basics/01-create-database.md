---
title: 建库与建表
order: 1
summary: 用 SQL 创建数据库和第一张表
tags: [MySQL, SQL]
updated: 2026-12-13
draft: false
---

## 学习目标

- 能创建数据库和数据表
- 理解主键与字段类型

## 正文

```sql
CREATE DATABASE whocare_demo;
USE whocare_demo;
CREATE TABLE student (
  id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(50) NOT NULL
);
```
