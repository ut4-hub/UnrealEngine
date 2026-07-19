// UE5 port compatibility shim.
#pragma once

#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "Engine/PawnIterator.h"

/**
 * UE5 removed UWorld::GetPawnIterator(), and FConstPawnIterator's constructor is
 * private with `friend UWorld` — so the engine's own shim is unreachable from game
 * code. UT4 iterates pawns with the TWeakObjectPtr-ish idiom `It->Get()` in ~36
 * places; this preserves that exactly over TActorIterator rather than rewriting
 * every loop body.
 */
struct FUTPawnIterRef
{
	APawn* P = nullptr;
	APawn* Get() const { return P; }
	operator APawn*() const { return P; }
	bool IsValid() const { return P != nullptr; }
};

class FUTConstPawnIterator
{
public:
	explicit FUTConstPawnIterator(UWorld* InWorld) : It(InWorld) {}

	explicit operator bool() const { return static_cast<bool>(It); }
	// Returns APawn* directly: UT4 does Cast<T>(*It), and Cast<> is a template
	// so it cannot go through FUTPawnIterRef's conversion operator.
	APawn* operator*() const { return *It; }
	TUniquePtr<FUTPawnIterRef> operator->() const { return MakeUnique<FUTPawnIterRef>(FUTPawnIterRef{ *It }); }
	FUTConstPawnIterator& operator++() { ++It; return *this; }
	FUTConstPawnIterator& operator++(int) { ++It; return *this; }

private:
	TActorIterator<APawn> It;
};
