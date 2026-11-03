import unittest

from sw.ontology import (EXTENSION, Sight, Transition, Trip, dumps, load, ordered, slug, trip_data,
                         trip_from)


def two_sights():
    return [Sight.parse("sw/a.py:10-20"), Sight.parse("sw/b.py:5-9")]


class SightTest(unittest.TestCase):
    def test_parse_and_spec(self):
        sight = Sight.parse("sw/a.py:10-20")
        self.assertEqual((sight.file, sight.begin, sight.end), ("sw/a.py", 10, 20))
        self.assertEqual(sight.spec, "sw/a.py:10-20")
        self.assertEqual(len(sight), 11)

    def test_one_line(self):
        self.assertEqual(Sight.parse("sw/a.py:7").spec, "sw/a.py:7-7")

    def test_bad_specs(self):
        for spec in ("sw/a.py", "sw/a.py:20-10", "sw/a.py:x-3", "sw/a.py:0-3"):
            with self.assertRaises(ValueError):
                Sight.parse(spec)

    def test_places_are_its_lines(self):
        sight = Sight.parse("sw/a.py:10-20")
        self.assertTrue(sight.has_place(()))
        self.assertTrue(sight.has_place((10,)))
        self.assertFalse(sight.has_place((21,)))
        self.assertFalse(sight.has_place((10, 1)))


class TripTest(unittest.TestCase):
    def test_id_from_name(self):
        self.assertEqual(slug("One tool call over HTTP"), "one-tool-call-over-http")
        self.assertEqual(Trip("A request arrives", two_sights()).id, "a-request-arrives")

    def test_places(self):
        trip = Trip("t", two_sights())
        for place in [(), (0,), (1,), (0, 15), (1, 9)]:
            self.assertTrue(trip.has_place(place), place)
        for place in [(2,), (0, 9), (1, 10), ("0",)]:
            self.assertFalse(trip.has_place(place), place)

    def test_calls_between_its_sights(self):
        call = Transition("calls", (0, 12), (1, 5))
        trip = Trip("t", two_sights(), [call])
        self.assertEqual(trip.transitions, [call])

    def test_refuses_wrong_transitions(self):
        for wrong in [Transition("call", (0, 12), (1, 5)),
                      Transition("calls", (0, 30), (1, 5)),
                      Transition("calls", (0, 12), (2, 5)),
                      Transition("own_trip", (0, 10), ())]:
            with self.assertRaises(ValueError):
                Trip("t", two_sights(), [wrong])

    def test_all_problems_in_one_message(self):
        with self.assertRaises(ValueError) as caught:
            Trip("t", two_sights(), [Transition("calls", (0, 30), (1, 5)),
                                     Transition("calls", (0, 12), (1, 50))])
        self.assertIn("source", str(caught.exception))
        self.assertIn("target", str(caught.exception))

    def test_messages_name_the_wrong_part(self):
        trip = Trip("t", two_sights())
        self.assertEqual(trip.place_problem((0, 99)), "sight 0: line 99 is not in sw/a.py:10-20")
        self.assertEqual(trip.place_problem((2, 5)), "sight 2 is not in the trip (sights 0 to 1)")
        problem = trip.problem(Transition("calls", (0, 12), (1, 50)))
        self.assertEqual(problem, "calls [0, 12] → [1, 50]: the target: sight 1: line 50 is not "
                                  "in sw/b.py:5-9")

    def test_moved_keeps_what_fits(self):
        fits, lost = Transition("calls", (0, 12), (1, 5)), Transition("calls", (0, 19), (1, 9))
        trip = Trip("t", two_sights(), [fits, lost], commit="c", kind="survey")
        moved = trip.moved([Sight.parse("sw/a.py:10-18"), Sight.parse("sw/b.py:5-9")])
        self.assertEqual((moved.name, moved.commit, moved.kind), ("t", "c", "survey"))
        self.assertEqual(moved.transitions, [fits])

    def test_kinds(self):
        self.assertEqual(Trip("t", two_sights(), kind="survey").kind, "survey")
        with self.assertRaises(ValueError):
            Trip("t", two_sights(), kind="tour")

    def test_is_a_sequence_of_sights(self):
        sights = two_sights()
        self.assertEqual(list(Trip("t", sights)), sights)


def trips(*names):
    return [Trip(name, two_sights()) for name in names]


class TripOfTripsTest(unittest.TestCase):
    def parent(self, transitions=()):
        first = Trip("First", two_sights())
        second = Trip("Second", [Sight.parse("sw/c.py:1-30")])
        return Trip("SightWalk", [first, second], transitions, commit="abc123")

    def test_places_go_through_trips(self):
        parent = self.parent()
        self.assertTrue(parent.of_trips)
        for place in [(), (0,), (0, 1), (1, 0, 30)]:
            self.assertTrue(parent.has_place(place), place)
        for place in [(2,), (0, 2), (1, 0, 31), ("first",)]:
            self.assertFalse(parent.has_place(place), place)
        self.assertEqual(parent.place_problem((2,)), "trip 2 is not in the trip (trips 0 to 1)")

    def test_transitions_between_trips_and_own_trip(self):
        leads = Transition("leads_to", (0, 1, 9), (1, 0, 1))
        own = Transition("own_trip", (0, 0, 10), (1,))
        parent = self.parent([leads, own])
        self.assertEqual(parent.transitions, [leads, own])
        self.assertEqual(parent.find("second"), parent.members[1])

    def test_own_trip_only_in_a_trip_of_trips(self):
        with self.assertRaises(ValueError):
            Trip("t", two_sights(), [Transition("own_trip", (0, 10), ())])

    def test_refuses_a_place_outside(self):
        with self.assertRaises(ValueError):
            self.parent([Transition("calls", (0, 0, 12), (2, 0, 1))])

    def test_nests_deeper(self):
        top = Trip("Top", [self.parent(), Trip("Other", trips("A"))])
        self.assertTrue(top.has_place((0, 1, 0, 30)))
        self.assertFalse(top.has_place((1, 0, 0, 3)))

    def test_never_sights_and_trips_together(self):
        with self.assertRaises(ValueError):
            Trip("Mixed", [Sight.parse("sw/a.py:1-2"), Trip("A", two_sights())])


class OrderedTest(unittest.TestCase):
    def test_follows_leads_to_from_a_start(self):
        c, a, b, d = trips("C", "A", "B", "D")
        trip = ordered(Trip("I", [c, a, b, d], [
            Transition("leads_to", (1, 1, 9), (2, 0)),
            Transition("leads_to", (2,), (0,)),
            Transition("calls", (3, 0, 12), (1, 0, 10))]))
        self.assertEqual([t.id for t in trip], ["a", "b", "c", "d"])
        self.assertIn(Transition("leads_to", (0, 1, 9), (1, 0)), trip.transitions)
        self.assertIn(Transition("calls", (3, 0, 12), (0, 0, 10)), trip.transitions)

    def test_what_is_needed_comes_first(self):
        trip = Trip("I", trips("A", "B", "C"), [
            Transition("leads_to", (0,), (1,)), Transition("unblocks", (2,), (1,))])
        self.assertEqual([t.id for t in ordered(trip)], ["a", "c", "b"])
        self.assertEqual([t.id for t in ordered(trip, ("leads_to",))], ["a", "b", "c"])

    def test_other_types_and_cycles(self):
        trip = Trip("I", trips("A", "B"), [Transition("comparable", (1,), (0,)),
                                           Transition("comparable", (0,), (1,))])
        self.assertEqual([t.id for t in ordered(trip, ("comparable",))], ["a", "b"])


class FilesTest(unittest.TestCase):
    def test_trip_round_trip(self):
        trip = Trip("T", two_sights(), [Transition("calls", (0, 12), (1, 5))], "c1", "survey")
        again = trip_from(trip_data(trip))
        self.assertEqual(trip_data(again), trip_data(trip))
        self.assertEqual(again.transitions, trip.transitions)

    def test_a_trip_of_trips_names_their_files(self):
        a, b = trips("A", "B")
        parent = Trip("I", [a, b], [Transition("own_trip", (0, 0, 10), (1,))], "c2")
        data = trip_data(parent, {"a": "a" + EXTENSION, "b": "b" + EXTENSION})
        self.assertEqual(data["trips"], ["a.sightwalk-trip", "b.sightwalk-trip"])
        self.assertNotIn("sights", data)
        files = {"d/i" + EXTENSION: data, "d/a" + EXTENSION: trip_data(a),
                 "d/b" + EXTENSION: trip_data(b)}
        again = load("d/i" + EXTENSION, files.get)
        self.assertEqual(trip_data(again, {"a": "a" + EXTENSION, "b": "b" + EXTENSION}), data)
        self.assertEqual((again.file, again.members[1].file), ("d/i" + EXTENSION, "d/b" + EXTENSION))

    def test_places_on_one_line(self):
        self.assertIn('"from": [0, 12]', dumps({"from": [0, 12], "sights": ["a.py:1-2"]}))


class WordsTest(unittest.TestCase):
    def test_trips_counted_in_both_languages(self):
        from sw import words
        words.set_language("pl")
        found = [words.trips_count(n) for n in (1, 2, 5, 12, 22, 37)]
        words.set_language("en")
        self.assertEqual(found, ["1 wycieczka", "2 wycieczki", "5 wycieczek", "12 wycieczek",
                                 "22 wycieczki", "37 wycieczek"])
        self.assertEqual([words.trips_count(n) for n in (1, 37)], ["1 trip", "37 trips"])


if __name__ == "__main__":
    unittest.main()


class OldFiles(unittest.TestCase):
    def test_101s_reads_as_unblocks_swapped(self):
        from sw.ontology import transition_from
        t = transition_from({"type": "101s", "from": [1, 5], "to": [0, 3]})
        self.assertEqual(t.parts(), ("unblocks", (0, 3), (1, 5)))

    def test_underlies_reads_as_unblocks(self):
        from sw.ontology import transition_from
        t = transition_from({"type": "underlies", "from": [0, 3], "to": [1, 5]})
        self.assertEqual(t.parts(), ("unblocks", (0, 3), (1, 5)))
