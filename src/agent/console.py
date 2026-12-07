"""Ввод пользователя и подтверждение действий в консоли."""

def read_message(prompt="Вы: "):
    print(prompt,end="")
    first=input()
    if first.strip()=="\"\"\"":
        print("Введите текст. Для завершения отдельной строкой введите \"\"\".")
        lines=[]
        while True:
            line=input()
            if line.strip()=="\"\"\"": break
            lines.append(line)
        return "\n".join(lines)
    return first

def ask_permission(question):
    answer=input(f"{question} [y/N]: ").strip().lower()
    return answer in ("y","yes","д","да")
