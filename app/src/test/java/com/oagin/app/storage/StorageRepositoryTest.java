package com.oagin.app.storage;

import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class StorageRepositoryTest {
    @Test public void preservesSelectedGameFolderNameInRelativePaths() {
        assertEquals("Jedi Academy/base/assets0.pk3",
                StorageRepository.appendRootDisplayName("Jedi Academy", "base/assets0.pk3"));
        assertEquals("Jedi Knight II/base/assets0.pk3",
                StorageRepository.appendRootDisplayName("Jedi Knight II", "base/assets0.pk3"));
    }

    @Test public void handlesEmptyRootAndChildPaths() {
        assertEquals("base/assets0.pk3",
                StorageRepository.appendRootDisplayName("", "base/assets0.pk3"));
        assertEquals("Jedi Academy",
                StorageRepository.appendRootDisplayName("Jedi Academy", ""));
    }
}
