import json
import re


# ---------- Terms ----------
class Term:
    def __eq__(self, other):
        return isinstance(other, Term) and repr(self) == repr(other)

    def __hash__(self):
        return hash(repr(self))


class Const(Term):
    def __init__(self, name: str):
        self.name = name

    def __repr__(self):
        return self.name


class Var(Term):
    def __init__(self, name: str):
        self.name = name

    def __repr__(self):
        return self.name


class Func(Term):
    def __init__(self, name: str, args: list):
        self.name = name
        self.args = args  # list of Term

    def __repr__(self):
        args_str = ", ".join([repr(a) for a in self.args])
        return f"{self.name}({args_str})"


# ---------- LGG Context ----------
class LGGContext:
    def __init__(self):
        self.map = {}  # (t1, t2) -> Var
        self.counter = 0

    def fresh_var(self):
        v = Var(f"X{self.counter}")
        self.counter += 1
        return v


def lgg(t1, t2, ctx: LGGContext):
    if t1 == t2:
        return t1

    key = (t1, t2)
    if key in ctx.map:
        return ctx.map[key]

    # 常量 vs 常量
    if isinstance(t1, Const) and isinstance(t2, Const):
        v = ctx.fresh_var()
        ctx.map[key] = v
        return v

    # 函数 vs 函数
    if isinstance(t1, Func) and isinstance(t2, Func):
        if t1.name != t2.name or len(t1.args) != len(t2.args):
            v = ctx.fresh_var()
            ctx.map[key] = v
            return v
        new_args = [lgg(a1, a2, ctx) for a1, a2 in zip(t1.args, t2.args)]
        return Func(t1.name, new_args)

    v = ctx.fresh_var()
    ctx.map[key] = v
    return v


# ---------- Action Parsing with Normalization ----------
def parse_action_normalized(action_str: str, freelook: str, pot_to_plant: dict):
    action_str = action_str.lower().strip()
    if action_str.startswith("focus on"):
        obj = action_str.replace("focus on", "").strip()
        return Func("focus", [Const(obj)])
    if action_str.startswith("pick up"):
        obj = action_str.replace("pick up", "").strip()
        if "flower pot" in obj:
            pattern = rf"{re.escape(obj)} \(containing a ([a-zA-Z ]+?) in"
            match = re.search(pattern, freelook)
            if match:
                plant_name = match.group(1).strip()
                pot_to_plant[obj] = plant_name
                return Func("pick_up", [Const(plant_name)])
            else:
                return Func("pick_up", [Const(obj)])
        else:
            return Func("pick_up", [Const(obj)])
    if action_str.startswith("move"):
        rest = action_str.replace("move", "").strip()
        obj, target = rest.split(" to ")
        obj = obj.strip()
        target = target.strip()
        if obj in pot_to_plant:
            obj_name = pot_to_plant[obj]
        else:
            obj_name = obj
        return Func("move", [Const(obj_name), Const(target)])
    return None


def episode_to_terms(actions, freelooks):
    terms = []
    pot_to_plant = {}
    for act, fl in zip(actions, freelooks):
        t = parse_action_normalized(act, fl, pot_to_plant)
        if t is not None:
            terms.append(t)
    return terms


# ---------- Induction ----------
def induce_program(episodes):
    programs = []
    for ep in episodes:
        actions = [step["action"] for step in ep["history"]]
        freelooks = [step.get("freelook", "") for step in ep["history"]]
        terms = episode_to_terms(actions, freelooks)
        programs.append(terms)
        print(terms)
    prog = programs[0]
    ctx = LGGContext()
    # print(prog)
    for p in programs[1:]:
        prog = [lgg(a, b, ctx) for a, b in zip(prog, p)]
        print(prog)
    return prog

def match_term(prog_term, val_term, theta):
    if isinstance(prog_term, Var):
        if prog_term.name in theta:
            return theta[prog_term.name] == val_term
        else:
            theta[prog_term.name] = val_term
            return True
    
    elif isinstance(prog_term, Const):
        return prog_term == val_term
    
    elif isinstance(prog_term, Func) and isinstance(val_term, Func):
        if prog_term.name != val_term.name or len(prog_term.args) != len(val_term.args):
            return False
        for pa, va in zip(prog_term.args, val_term.args):
            if not match_term(pa, va, theta):
                return False
        return True
    
    return False

def normalize_episode_for_validation(episode):
    pot_to_plant = {}
    normalized_terms = []

    for step in episode["history"]:
        action = step["action"].lower()
        freelook = step.get("freelook", "")
        if action.startswith("focus on"):
            obj = action.replace("focus on", "").strip()
            normalized_terms.append(Func("focus", [Const(obj)]))
        elif action.startswith("pick up"):
            obj = action.replace("pick up", "").strip()
            if "flower pot" in obj:
                pattern = rf"{re.escape(obj)} \(containing a ([a-zA-Z ]+?) in"
                match = re.search(pattern, freelook)
                if match:
                    plant_name = match.group(1).strip()
                    pot_to_plant[obj] = plant_name
                    normalized_terms.append(Func("pick_up", [Const(plant_name)]))
                else:
                    normalized_terms.append(Func("pick_up", [Const(obj)]))
            else:
                normalized_terms.append(Func("pick_up", [Const(obj)]))
        elif action.startswith("move"):
            rest = action.replace("move", "").strip()
            obj, target = rest.split(" to ")
            obj = obj.strip()
            target = target.strip()
            if obj in pot_to_plant:
                obj_name = pot_to_plant[obj]
            else:
                obj_name = obj
            normalized_terms.append(Func("move", [Const(obj_name), Const(target)]))
    return normalized_terms


def validate_program_with_theta(program, validation_episodes):
    correct_eps = 0
    for ep in validation_episodes:
        val_terms = normalize_episode_for_validation(ep)
        theta = {}
        all_match = True
        for p_term, v_term in zip(program, val_terms):
            if not match_term(p_term, v_term, theta):
                all_match = False
                break
        if all_match:
            correct_eps += 1
    coverage = correct_eps / len(validation_episodes)
    print(f"完全匹配的 episode 比例: {coverage:.2%}")

# ---------- Main ----------
if __name__ == "__main__":
    episodes = []
    for i in range(1, 31):
        with open(f"datasets_all/episode{i}.json", "r", encoding="utf-8") as f:
            data = json.load(f)
            episodes.append(data)

    program = induce_program(episodes)
    # print("归纳结果：", program)

    valid_episodes = []
    for i in range(31, 41):
        with open(f"datasets_all/episode{i}.json", "r", encoding="utf-8") as f:
            data = json.load(f)
            valid_episodes.append(data)
    validate_program_with_theta(program, valid_episodes)


