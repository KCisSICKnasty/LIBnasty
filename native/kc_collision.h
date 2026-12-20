#pragma once

#include <windows.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <initializer_list>

namespace kc_collision
{
	using Predicate = bool (*)(const void* a_refr);
	using LogFn = void (*)(const char* a_text);

	constexpr std::uint32_t kMagic = 0x4B434331;
	constexpr std::uint32_t kLayout = 1;
	constexpr int kMaxPredicates = 8;
	constexpr std::uint64_t kSiteID = 2278536;
	constexpr std::uint32_t kSiteOffset = 0x5DE;
	constexpr std::uint32_t kResumeOffset = 0x0E;
	constexpr std::uint8_t kSiteBytes[9] = { 0x8B, 0x88, 0x00, 0x03, 0x00, 0x00, 0xC1, 0xE9, 0x1B };

	struct Shared
	{
		std::uint32_t magic;
		std::uint32_t layout;
		volatile LONG claim;
		volatile LONG installed;
		char owner[32];
		volatile LONG count;
		volatile std::uint64_t predicates[kMaxPredicates];
	};

	inline Shared* g_shared = nullptr;
	inline HANDLE g_mapping = nullptr;

	inline void Say(LogFn a_log, const char* a_fmt, const char* a_arg = "")
	{
		if (!a_log) {
			return;
		}
		char buf[256];
		std::snprintf(buf, sizeof(buf), a_fmt, a_arg);
		a_log(buf);
	}

	inline Shared* Open()
	{
		if (g_shared) {
			return g_shared;
		}
		char name[96];
		std::snprintf(name, sizeof(name), "Local\\KC_PlayerActorCollisionHook_v1_%lu", GetCurrentProcessId());
		g_mapping = CreateFileMappingA(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, sizeof(Shared), name);
		if (!g_mapping) {
			return nullptr;
		}
		auto* view = static_cast<Shared*>(MapViewOfFile(g_mapping, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(Shared)));
		if (!view) {
			return nullptr;
		}
		if (InterlockedCompareExchange(reinterpret_cast<volatile LONG*>(&view->magic), static_cast<LONG>(kMagic), 0) == 0) {
			view->layout = kLayout;
		}
		g_shared = view;
		return view;
	}

	inline bool IsTeammate(const void* a_refr)
	{
		auto* p = static_cast<const std::uint8_t*>(a_refr);
		if (p[0x1A] != 0x41) {
			return false;
		}
		std::uint32_t flags = 0;
		std::memcpy(&flags, p + 0x2D0, sizeof(flags));
		return ((flags >> 26) & 1u) != 0;
	}

	inline bool __cdecl SkipCollision(const void* a_refr)
	{
		if (!a_refr) {
			return false;
		}
		__try {
			if (IsTeammate(a_refr)) {
				return true;
			}
			Shared* s = g_shared;
			if (s) {
				LONG n = s->count;
				for (LONG i = 0; i < n && i < kMaxPredicates; ++i) {
					auto fn = reinterpret_cast<Predicate>(s->predicates[i]);
					if (fn && fn(a_refr)) {
						return true;
					}
				}
			}
		} __except (EXCEPTION_EXECUTE_HANDLER) {
			return false;
		}
		return false;
	}

	inline bool AddPredicate(Predicate a_fn)
	{
		Shared* s = Open();
		if (!s || !a_fn) {
			return false;
		}
		LONG slot = InterlockedIncrement(&s->count) - 1;
		if (slot >= kMaxPredicates) {
			InterlockedDecrement(&s->count);
			return false;
		}
		s->predicates[slot] = reinterpret_cast<std::uint64_t>(a_fn);
		return true;
	}

	inline void* AllocNear(std::uintptr_t a_target, std::size_t a_size)
	{
		SYSTEM_INFO si;
		GetSystemInfo(&si);
		const std::uintptr_t gran = si.dwAllocationGranularity;
		const std::uintptr_t lo = a_target > 0x70000000 ? a_target - 0x70000000 : gran;
		const std::uintptr_t hi = a_target + 0x70000000;
		for (std::uintptr_t addr = (a_target & ~(gran - 1)); addr > lo; addr -= gran) {
			if (void* p = VirtualAlloc(reinterpret_cast<void*>(addr), a_size, MEM_RESERVE | MEM_COMMIT, PAGE_EXECUTE_READWRITE)) {
				return p;
			}
		}
		for (std::uintptr_t addr = (a_target & ~(gran - 1)) + gran; addr < hi; addr += gran) {
			if (void* p = VirtualAlloc(reinterpret_cast<void*>(addr), a_size, MEM_RESERVE | MEM_COMMIT, PAGE_EXECUTE_READWRITE)) {
				return p;
			}
		}
		return nullptr;
	}

	inline std::size_t BuildStub(std::uint8_t* a_out, std::uintptr_t a_site)
	{
		std::size_t n = 0;
		auto put = [&](std::initializer_list<std::uint8_t> a_bytes) {
			for (auto b : a_bytes) {
				a_out[n++] = b;
			}
		};
		auto put64 = [&](std::uint64_t a_v) {
			std::memcpy(a_out + n, &a_v, 8);
			n += 8;
		};
		put({ 0x50, 0x51, 0x52, 0x41, 0x50, 0x41, 0x51, 0x41, 0x52, 0x41, 0x53 });
		put({ 0x48, 0x81, 0xEC, 0x88, 0x00, 0x00, 0x00 });
		for (std::uint8_t i = 0; i < 6; ++i) {
			put({ 0xF3, 0x0F, 0x7F, static_cast<std::uint8_t>(0x44 | (i << 3)), 0x24, static_cast<std::uint8_t>(0x20 + i * 0x10) });
		}
		put({ 0x48, 0x8B, 0x88, 0xE0, 0x03, 0x00, 0x00 });
		put({ 0x49, 0xBB });
		put64(reinterpret_cast<std::uint64_t>(&SkipCollision));
		put({ 0x41, 0xFF, 0xD3 });
		put({ 0x88, 0x84, 0x24, 0x80, 0x00, 0x00, 0x00 });
		for (std::uint8_t i = 0; i < 6; ++i) {
			put({ 0xF3, 0x0F, 0x6F, static_cast<std::uint8_t>(0x44 | (i << 3)), 0x24, static_cast<std::uint8_t>(0x20 + i * 0x10) });
		}
		put({ 0xF6, 0x84, 0x24, 0x80, 0x00, 0x00, 0x00, 0x01 });
		put({ 0x48, 0x8D, 0xA4, 0x24, 0x88, 0x00, 0x00, 0x00 });
		put({ 0x41, 0x5B, 0x41, 0x5A, 0x41, 0x59, 0x41, 0x58, 0x5A, 0x59, 0x58 });
		put({ 0x75, 0x14 });
		put({ 0x8B, 0x88, 0x00, 0x03, 0x00, 0x00 });
		put({ 0xFF, 0x25, 0x00, 0x00, 0x00, 0x00 });
		put64(a_site + 6);
		put({ 0xFF, 0x25, 0x00, 0x00, 0x00, 0x00 });
		put64(a_site + kResumeOffset);
		return n;
	}

	inline const char* ThirdPartyDll()
	{
		static const char* names[] = { "DisableCompanionCollisionAE.dll", "DisableCompanionCollision.dll", "DisableCompanionCollisionNG.dll" };
		for (auto* name : names) {
			if (GetModuleHandleA(name)) {
				return name;
			}
		}
		return nullptr;
	}

	inline bool Install(const char* a_self, std::uintptr_t a_function, bool a_supportedRuntime, LogFn a_log)
	{
		Shared* s = Open();
		if (!s) {
			Say(a_log, "Player collision: shared state unavailable, hook not installed");
			return false;
		}
		if (const char* other = ThirdPartyDll()) {
			Say(a_log, "Player collision: %s is loaded, so this fix stays off to avoid a clash", other);
			return false;
		}
		if (InterlockedCompareExchange(&s->claim, 1, 0) != 0) {
			Say(a_log, "Player collision: hook owned by %s, not patching again", const_cast<const char*>(s->owner));
			return false;
		}
		std::strncpy(s->owner, a_self, sizeof(s->owner) - 1);
		if (!a_supportedRuntime) {
			Say(a_log, "Player collision: not enabled on this runtime yet, AE 1.11.x only");
			return false;
		}
		if (!a_function) {
			Say(a_log, "Player collision: address %s missing from the Address Library", "2278536");
			return false;
		}
		const std::uintptr_t site = a_function + kSiteOffset;
		if (std::memcmp(reinterpret_cast<const void*>(site), kSiteBytes, sizeof(kSiteBytes)) != 0) {
			Say(a_log, "Player collision: game code at the hook site does not match, already patched by another mod or a different build");
			return false;
		}
		auto* page = static_cast<std::uint8_t*>(AllocNear(site, 0x1000));
		if (!page) {
			Say(a_log, "Player collision: no memory near the hook site");
			return false;
		}
		std::size_t len = BuildStub(page, site);
		auto* slot = page + ((len + 15) & ~static_cast<std::size_t>(15));
		const std::uint64_t stubAddr = reinterpret_cast<std::uint64_t>(page);
		std::memcpy(slot, &stubAddr, 8);
		FlushInstructionCache(GetCurrentProcess(), page, 0x1000);
		const auto rel = static_cast<std::int64_t>(reinterpret_cast<std::uintptr_t>(slot)) - static_cast<std::int64_t>(site + 6);
		if (rel > INT32_MAX || rel < INT32_MIN) {
			Say(a_log, "Player collision: jump slot out of range");
			return false;
		}
		std::uint8_t patch[6] = { 0xFF, 0x25 };
		const auto rel32 = static_cast<std::int32_t>(rel);
		std::memcpy(patch + 2, &rel32, 4);
		DWORD old = 0;
		if (!VirtualProtect(reinterpret_cast<void*>(site), sizeof(patch), PAGE_EXECUTE_READWRITE, &old)) {
			Say(a_log, "Player collision: could not unprotect the hook site");
			return false;
		}
		std::memcpy(reinterpret_cast<void*>(site), patch, sizeof(patch));
		VirtualProtect(reinterpret_cast<void*>(site), sizeof(patch), old, &old);
		FlushInstructionCache(GetCurrentProcess(), reinterpret_cast<void*>(site), sizeof(patch));
		InterlockedExchange(&s->installed, 1);
		Say(a_log, "Player collision: hook installed by %s", a_self);
		return true;
	}
}
