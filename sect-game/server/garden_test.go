package main

import "testing"

func TestGardenCycle(t *testing.T) {
	s := State{Name: "旧档", Last: 100, Buildings: map[string]int{"药园": 1}, Students: []Card{{ID: "first"}}}
	settle(&s, 100)
	do := func(op, v string, n int64) error {
		settle(&s, n)
		err := apply(&s, Action{op, v}, n)
		settle(&s, n)
		return err
	}
	g := s.Garden
	if do("gardenSow", "1", 100) == nil || do("gardenAssign", "unknown", 100) == nil {
		t.Fatal("invalid actions")
	}
	if do("gardenAssign", "first", 100) != nil || do("gardenSow", "1", 100) != nil || do("gardenSow", "1", 100) == nil {
		t.Fatal("sowing")
	}
	if do("gardenBoost", "1", 101) != nil || g.Herbs != 3 || g.Boosts != 0 || g.Seeds != 2 || do("gardenBoost", "1", 101) == nil {
		t.Fatal("boost")
	}
	if do("gardenSow", "2", 102) != nil {
		t.Fatal("second crop")
	}
	settle(&s, 131)
	if g.Herbs != 3 {
		t.Fatal("early")
	}
	settle(&s, 1000)
	settle(&s, 2000)
	if g.Herbs != 6 || g.Ready != 0 || g.Boosts != 0 {
		t.Fatal("offline settlement")
	}
}
