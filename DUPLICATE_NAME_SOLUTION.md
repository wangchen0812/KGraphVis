# 重名人物处理方案实现总结

## 问题描述

系统中存在重名人物（如两位许德厚前辈），需要通过出生地和出生日期来精确区分。

## 解决方案

采用**方案1：传递完整人物对象**，从只传递 `person_name` 改为传递包含 `name`、`birth_place`、`birth_date` 的完整对象。

---

## 修改内容

### 后端修改

#### 1. `app.py`

**修改点 1：群聊候选人物API**
- 路由：`/api/persons/group-chat-candidates`
- 修改：返回结果中增加 `birth_place` 字段
- 目的：让前端获取完整人物信息

**修改点 2：人物聊天API**
- 路由：`/ai/person_chat`
- 修改：
  - 接收 `person_data` 对象（包含 name, birth_place, birth_date）
  - 同时保留 `person_name` 参数（向后兼容）
  - 提取完整信息传递给 agent
- 日志：区分完整对象请求和仅名称请求

**修改点 3：流式调用**
- 修改：将 `birth_place` 和 `birth_date` 传递给 `agent.person_roleplay_chat()`

#### 2. `agent.py`

**修改点 1：`person_roleplay_chat` 方法签名**
```python
def person_roleplay_chat(self, person_name: str, chat_history: List[Dict], user_message: str, 
                        birth_place: str = None, birth_date: str = None)
```

**修改点 2：精确匹配查询**
- 构建 WHERE 条件：`p.name = "许德厚" AND p.birth_place = "河南省..." AND p.birth_date = "1920年4月26日"`
- 确保查询到正确的重名人物

**修改点 3：缓存键优化**
- 旧方式：`person_roleplay_context:许德厚`
- 新方式：`person_roleplay_context:许德厚_河南省洛阳市孟津县..._1920年4月26日`
- 避免重名人物缓存冲突

---

### 前端修改

#### 1. `PersonChat.vue`

**修改点 1：Props**
```vue
personName: { type: String, required: false },  // 改为可选
personData: { type: Object, required: false },  // 新增完整对象
```

**修改点 2：状态管理**
```javascript
const currentPersonData = ref(props.personData || { 
  name: props.personName, 
  birth_place: null, 
  birth_date: null 
});
```

**修改点 3：头像获取**
```javascript
const personAvatar = computed(() => {
  return getPersonAvatar(
    currentPersonData.value.name, 
    currentPersonData.value.birth_place, 
    currentPersonData.value.birth_date
  );
});
```

**修改点 4：API调用**
```javascript
body: JSON.stringify({
  person_data: currentPersonData.value,  // 传递完整对象
  person_name: currentPersonName.value,  // 保留向后兼容
  chat_history: allChats.value[currentPersonName.value],
  user_message: message
})
```

**修改点 5：`getPersonAvatar` 函数**
- 支持 `birthPlace` 和 `birthDate` 参数
- 先用普通名称查找，再用扩展名称查找（重名处理）

#### 2. `InfoPanel.vue`

**修改点：调用 PersonChat 时传递完整对象**
```vue
<PersonChat 
  :personData="{
    name: selectedItem.data.name,
    birth_place: selectedItem.data.properties?.birth_place || null,
    birth_date: selectedItem.data.properties?.birth_date || null
  }"
  @close="showChat = false" 
/>
```

#### 3. `GroupChat.vue`

**修改点 1：`getPersonAvatar` 函数**
- 同 PersonChat，支持重名处理

**修改点 2：新增 `getPersonInfo` 辅助函数**
```javascript
function getPersonInfo(personName) {
  // 从 selectedPersons、currentGroupPersons 或 allPersons 中查找完整信息
  let person = selectedPersons.value.find(p => p.name === personName);
  if (!person) person = currentGroupPersons.value.find(p => p.name === personName);
  if (!person) person = allPersons.value.find(p => p.name === personName);
  return person || { name: personName, birth_place: null, birth_date: null };
}
```

**修改点 3：调用头像时传递完整信息**
```vue
<!-- 人物卡片 -->
<img :src="getPersonAvatar(person.name, person.birth_place, person.birth_date)" />

<!-- 消息头像 -->
<script>
function getMessageAvatar(speaker) {
  if (speaker === '用户') return userAvatar_GroupChat;
  const personInfo = getPersonInfo(speaker);
  return getPersonAvatar(personInfo.name, personInfo.birth_place, personInfo.birth_date);
}
</script>
```

---

## 工作流程

### 单人聊天

1. **InfoPanel** 从节点 properties 中提取 `birth_place` 和 `birth_date`
2. 传递完整 `personData` 对象给 **PersonChat**
3. **PersonChat** 调用 API 时发送完整对象
4. **后端** 使用精确条件查询数据库
5. **前端** 使用完整信息获取正确头像

### 群聊

1. **后端** `/api/persons/group-chat-candidates` 返回包含 `birth_place` 的人物列表
2. **GroupChat** 存储完整人物对象数组
3. 显示人物卡片时，传递完整信息给 `getPersonAvatar`
4. 消息头像通过 `getPersonInfo` 获取完整信息，再调用 `getPersonAvatar`

---

## 兼容性

- ✅ **向后兼容**：同时支持传递 `person_name`（字符串）和 `person_data`（对象）
- ✅ **降级处理**：如果没有 `birth_place` 和 `birth_date`，自动降级使用普通名称查找
- ✅ **现有功能**：不影响非重名人物的正常使用

---

## 测试建议

### 测试场景 1：重名人物聊天
- 在图谱中点击"许德厚（河南）"节点
- 点击"对话"按钮
- 验证：
  - ✅ 显示正确的头像
  - ✅ 后端查询到正确人物的信息
  - ✅ 对话内容符合该人物背景

### 测试场景 2：群聊中的重名人物
- 创建包含"许德厚"的群聊
- 验证：
  - ✅ 人物选择界面显示正确头像
  - ✅ 聊天消息中显示正确头像
  - ✅ 后端能区分不同的许德厚

### 测试场景 3：向后兼容
- 使用旧的 API 调用方式（仅传 `person_name`）
- 验证：
  - ✅ 仍然可以正常工作
  - ✅ 对于非重名人物，功能正常

---

## 文件夹命名规范

### 非重名人物
```
src/assets/person/images/李先念/
src/assets/person/videos/李先念/
```

### 重名人物
```
src/assets/person/images/许德厚_河南省洛阳市孟津县（孟津县）长华镇九泉乡田沟村_1920年4月26日/
src/assets/person/videos/许德厚_河南省洛阳市孟津县（孟津县）长华镇九泉乡田沟村_1920年4月26日/
```

**重要**：文件夹名称必须与数据库中的 `birth_place` 和 `birth_date` 字段**完全一致**（包括标点符号）。

---

## 实现完成 ✅

- ✅ 后端 API 支持完整人物对象
- ✅ 后端精确查询重名人物
- ✅ 前端传递完整人物信息
- ✅ 头像获取支持重名处理
- ✅ 群聊支持重名人物
- ✅ 向后兼容性保留

## 下一步

刷新前端和重启后端，测试重名人物的对话功能是否正常工作。
