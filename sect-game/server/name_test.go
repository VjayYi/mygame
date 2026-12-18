package main

import "testing"

func TestVisitorsNamesAndReopen(t *testing.T) {
	s := State{Name: "测试宗", Students: []Card{{Name: "陆青竹"}}, Last: 1}
	seen := map[string]bool{"陆青竹": true}
	now := int64(1)
	for round := 0; round < 24; round++ {
		now += 4 * interval
		settle(&s, now)
		if len(s.Gate) != 4 {
			t.Fatal("missing visitors")
		}
		for _, c := range s.Gate {
			if seen[c.Name] {
				t.Fatalf("duplicate %s", c.Name)
			}
			seen[c.Name] = true
		}
		first := s.Gate[0]
		settle(&s, now)
		if s.Gate[0] != first {
			t.Fatal("reopen changed visitor")
		}
		s.Students = append(s.Students, s.Gate...)
		s.Gate = nil
	}
}
