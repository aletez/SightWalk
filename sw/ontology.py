"""SightWalk's ontology (Jakub, see DECISIONS.md): sights and trips of sights or of trips, the
places in them and the transitions between places. Pure, no Sublime API: the Sublime side holds
these objects (composition), it does not inherit from them."""

import json
import os
import re

# The transition types, each with the trips it may stand in (Jakub: the feature in the type, not
# a second list): any trip, or only a trip of trips.
TYPES = {"calls": "any", "returns": "any", "leads_to": "any", "unblocks": "any",
         "passes_data": "any", "comparable": "any", "own_trip": "trips"}
TRIP_TYPES = tuple(name for name, trips in TYPES.items() if trips == "any")
KINDS = ("run", "comparison", "survey")


def slug(name):
    """An id from a name: "One tool call over HTTP" → "one-tool-call-over-http"."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


class Collection:
    """Members one level down, without order. A place in it is a path of member keys, of any
    length from 0 (the collection itself)."""

    def __init__(self, members):
        self.members = list(members)

    def member(self, key):
        """The member a key names, or None."""
        return None

    def has_place(self, path):
        return self.place_problem(path) is None

    def place_problem(self, path):
        """Why path is no place in the collection, or None if it is one."""
        if not path:
            return None
        found = self.member(path[0])
        if found is None:
            return "%s is not in %s" % (self.member_label(path[0]), self.label())
        if len(path) == 1:
            return None
        if not isinstance(found, Collection):
            return "%s has nothing inside" % self.member_label(path[0])
        why = found.place_problem(path[1:])
        return why and "%s: %s" % (self.member_label(path[0]), why)

    def label(self):
        """How a message names the collection."""
        return "it"

    def member_label(self, key):
        return repr(key)


class Sequence(Collection):
    """A collection whose members come in order: one can walk it. Its members' keys are their
    indices."""

    def __iter__(self):
        return iter(self.members)

    def __len__(self):
        return len(self.members)

    def member(self, key):
        ok = isinstance(key, int) and 0 <= key < len(self.members)
        return self.members[key] if ok else None


class Transition:
    """A typed arrow from a source place to a target place. It reads as a sentence whose
    predicate is true of the source: "source calls target"."""

    def __init__(self, type, source, target):
        self.type, self.source, self.target = type, tuple(source), tuple(target)

    def __eq__(self, other):
        return isinstance(other, Transition) and self.parts() == other.parts()

    def __repr__(self):
        return "Transition%r" % (self.parts(),)

    def parts(self):
        return self.type, self.source, self.target


class Network(Collection):
    """A collection with a bag of transitions between its places. Self-contained: it knows only
    itself and its members. Its lines are those of one commit."""

    def __init__(self, name, members, transitions=(), commit=None):
        super().__init__(members)
        self.name, self.id, self.commit = name, slug(name), commit
        self.transitions = []
        problems = [self.problem(t) for t in transitions]
        if any(problems):
            raise ValueError("%s: %s." % (self.name, "; ".join(p for p in problems if p)))
        self.transitions = list(transitions)

    def add(self, transition):
        """Adds a transition after checking it; ValueError says what is wrong."""
        problem = self.problem(transition)
        if problem:
            raise ValueError("%s: %s" % (self.name, problem))
        self.transitions.append(transition)

    def problem(self, transition):
        if transition.type not in TYPES:
            return "unknown transition type %r (types: %s)" % (transition.type, ", ".join(TYPES))
        if TYPES[transition.type] == "trips" and not getattr(self, "of_trips", False):
            return "%s belongs to a trip of trips" % transition.type
        for end in ("source", "target"):
            why = self.place_problem(getattr(transition, end))
            if why:
                return "%s %s → %s: the %s: %s" % (
                    transition.type, list(transition.source), list(transition.target), end, why)
        return None


class Sight(Sequence):
    """A range of a file's lines, in order. Its members' keys are the line numbers."""

    def __init__(self, file, begin, end):
        super().__init__(range(begin, end + 1))
        self.file, self.begin, self.end = file, begin, end

    @classmethod
    def parse(cls, spec):
        """A sight from "file:begin-end", or "file:line" for one line."""
        found = re.match(r"^(.+):(\d+)(?:-(\d+))?$", str(spec))
        begin, end = (int(found.group(2)), int(found.group(3) or found.group(2))) if found \
            else (0, 0)
        if not found or not 1 <= begin <= end:
            raise ValueError("%r is no sight: write file:begin-end" % spec)
        return cls(found.group(1), begin, end)

    @property
    def spec(self):
        return "%s:%d-%d" % (self.file, self.begin, self.end)

    def member(self, key):
        return key if isinstance(key, int) and self.begin <= key <= self.end else None

    def label(self):
        return self.spec

    def member_label(self, key):
        return "line %r" % (key,)


class Trip(Sequence, Network):
    """A sequence read in order: whatever one show opens, or a trip kept in a file. Its members
    are sights, each one function at most, whole or a fragment; or trips, so trips nest at any
    depth with no name for each level (Jakub, 2026-11-03: tour and informator were one thing
    too many). For now a trip holds one or the other, never both. Of a kind (a run, the default;
    a comparison; a survey), and a network of transitions between its places: ⟨⟩, ⟨member⟩ or
    deeper, a member by its index (the user reads a sight by its name, (a), (b), see
    spec.sight_name). Its story, told by its Pioneer, ties it together (Jakub, 2026-10-20)."""

    def __init__(self, name, members, transitions=(), commit=None, kind="run", story=""):
        if kind not in KINDS:
            raise ValueError("%s: unknown kind %r (kinds: %s)" % (name, kind, ", ".join(KINDS)))
        kinds = {type(member) for member in members}
        if not kinds <= {Sight, Trip} or len(kinds) > 1:
            raise ValueError("%s: members are all sights or all trips" % name)
        self.kind, self.story, self.file = kind, story, None  # file: where it was read from
        Network.__init__(self, name, members, transitions, commit)

    @property
    def of_trips(self):
        return bool(self.members) and isinstance(self.members[0], Trip)

    def label(self):
        return "the trip (%s 0 to %d)" % ("trips" if self.of_trips else "sights", len(self) - 1)

    def member_label(self, key):
        return "%s %r" % ("trip" if self.of_trips else "sight", key)

    def find(self, id):
        """The member trip whose id is id, or None."""
        return next((trip for trip in self.members if getattr(trip, "id", None) == id), None)

    def moved(self, sights):
        """The same trip over sights at new ranges (an edit moved them), keeping the transitions
        that still fit."""
        trip = Trip(self.name, sights, commit=self.commit, kind=self.kind, story=self.story)
        trip.transitions = [t for t in self.transitions if not trip.problem(t)]
        return trip


def ordered(trip, types=("leads_to", "unblocks")):
    """trip with its member trips in reading order (Jakub): from each one nothing leads to, on
    along leads_to, depth first; one that unblocks another comes before it. Members left over
    follow in their order. The transitions follow their members to their new places."""
    nexts, needs = {}, {}
    for t in trip.transitions:
        if t.type in types and t.source and t.target and t.source[0] != t.target[0]:
            if t.type == "unblocks":  # the target needs the source understood first
                needs.setdefault(t.target[0], []).append(t.source[0])
            else:
                nexts.setdefault(t.source[0], []).append(t.target[0])
    reached = {target for targets in nexts.values() for target in targets}
    order = []
    for key in sorted(range(len(trip)), key=lambda key: key in reached):
        visit(key, nexts, needs, order, set())
    new = {old: i for i, old in enumerate(order)}
    moved = lambda place: (new[place[0]],) + tuple(place[1:]) if place else ()  # noqa: E731
    return Trip(trip.name, [trip.members[key] for key in order],
                [Transition(t.type, moved(t.source), moved(t.target)) for t in trip.transitions],
                trip.commit, trip.kind, trip.story)


def visit(key, nexts, needs, order, seen):
    if key in order or key in seen:
        return
    seen.add(key)
    for need in needs.get(key, []):
        visit(need, nexts, needs, order, seen)
    order.append(key)
    for target in nexts.get(key, []):
        visit(target, nexts, needs, order, seen)


# Files: one format for a trip at any level, JSON in a .sightwalk-trip file (Jakub, 2026-11-03,
# named after its first implementation, as .tmLanguage and .sublime-syntax). A trip of trips
# names its members' files, relative to its own, so each stays self-contained and can serve
# several trips.

EXTENSION = ".sightwalk-trip"


def transition_data(transition):
    return {"type": transition.type, "from": list(transition.source),
            "to": list(transition.target)}


def transition_from(data):
    """A transition from a file; the old "101s" (target needed first) reads as unblocks, its
    ends swapped (Jakub, 2026-10-20: the arrow runs as the trip is read), and the short-lived
    "underlies" as unblocks."""
    if data.get("type") == "101s":
        data = dict(data, type="unblocks", **{"from": data.get("to"), "to": data.get("from")})
    if data.get("type") == "underlies":
        data = dict(data, type="unblocks")
    return Transition(data.get("type"), data.get("from") or (), data.get("to") or ())


def trip_data(trip, files=None):
    """files: {member trip's id: its file, relative to this one's}, for a trip of trips."""
    data = {"name": trip.name, "kind": trip.kind, "commit": trip.commit, "story": trip.story}
    if trip.of_trips:
        data["trips"] = [files[member.id] for member in trip]
    else:
        data["sights"] = [sight.spec for sight in trip]
    data["transitions"] = [transition_data(t) for t in trip.transitions]
    return data


def trip_from(data, trips=None):
    """trips: the member trips, read from the files data names, for a trip of trips."""
    members = trips if "trips" in data else [Sight.parse(spec) for spec in data["sights"]]
    return Trip(data["name"], members, [transition_from(t) for t in data.get("transitions", [])],
                data.get("commit"), data.get("kind", "run"), data.get("story", ""))


def load(path, read):
    """The trip in the file path, its member trips read from theirs; read(path) gives a file's
    data."""
    data = read(path)
    folder = os.path.dirname(path)
    trips = [load(os.path.normpath(os.path.join(folder, file)), read)
             for file in data.get("trips", [])]
    trip = trip_from(data, trips)
    trip.file = path
    return trip


def dumps(data):
    """JSON for a trip's file: indented, each place on one line, [3, 42]."""
    text = json.dumps(data, indent=1, ensure_ascii=False)
    return re.sub(r"\[\s*([^\[\]{}\"]*?)\s*\]",
                  lambda m: "[%s]" % re.sub(r",\s+", ", ", m.group(1)), text) + "\n"
