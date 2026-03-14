import sqlite3

conn = sqlite3.connect('data/weibo_analysis.db')
cursor = conn.cursor()

print("text_content表结构:")
cursor.execute('PRAGMA table_info(text_content)')
for row in cursor.fetchall():
    print(row)

print("\ninteraction_data表结构:")
cursor.execute('PRAGMA table_info(interaction_data)')
for row in cursor.fetchall():
    print(row)

print("\nuser_stance表结构:")
cursor.execute('PRAGMA table_info(user_stance)')
for row in cursor.fetchall():
    print(row)

conn.close()
